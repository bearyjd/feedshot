"""Wake the scanner ahead of a scan, on a thread of its own, never beside a scanner job.

A sleeping scanner takes many seconds to answer, so the app says hello as soon as it has found one
and again when the user comes back to it after a break. That is not a ``Worker`` job: it would
keep the page previews and the past scans waiting. The USB interface can only be claimed once, so a
job that opens the scanner takes it with ``Waker.hold``, which first waits for a running wake to
end; no wake starts while it is held.
"""

import logging
import os
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from fastfoto_linux.scanner import ScanCancelledError, ScannerStuckError, ScanTarget
from fastfoto_linux.scanner.errors import NO_ANSWER_MESSAGE
from fastfoto_linux.scanner.precheck import (
    FORCE_ENV_VAR,
    SKIP_ENV_VAR,
    precheck_applies,
    wake_scanner,
)

logger = logging.getLogger(__name__)

WAKE_AGAIN_AFTER_S = 60.0  # the shortest sleep timer: a scanner spoken to since is still awake
CANCEL_POLL_S = 0.1  # how long a cancel waits to be noticed by a job that waits for a wake


class WakeWaitCancelledError(ScanCancelledError):
    """The job was cancelled before it had the scanner: it was still waking up."""


class WakeUnansweredError(ScannerStuckError):
    """The wake the job waited for ended without an answer: the job need not ask again."""

    def __init__(self) -> None:
        super().__init__(NO_ANSWER_MESSAGE)


@dataclass(frozen=True)
class WakeReport:
    """``waking``: a wake takes noticeable time. Otherwise it has ended; ``seconds`` says how long
    the scanner took to answer, None when it did not."""

    waking: bool
    seconds: float | None = None


class Waker:
    """One wake at a time, and the lock between it and the jobs that use the scanner.

    ``report`` is called on the wake's thread. ``safe`` says whether anything may be sent now.
    A wake that fails is only logged: the check before a scan says what is wrong, or ``hold``
    does to a job that has waited for that wake.
    """

    def __init__(
        self,
        report: Callable[[WakeReport], None],
        discover: Callable[[], ScanTarget],
        *,
        wake: Callable[..., bool] | None = None,
        safe: Callable[[], bool] = lambda: True,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._report = report
        self._discover = discover
        self._wake = wake_scanner if wake is None else wake
        self._safe = safe
        self._clock = clock
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        # Guards the fields below; notified when a wake turns out slow and when it ends.
        self._changed = threading.Condition()
        self._waking = False
        self._slow = False
        self._silent = False  # the running or latest wake got no answer
        self._held = False
        self._unanswered: str | None = None  # the device that stayed silent when last spoken to
        self._last: tuple[str, float] | None = None  # the device last spoken to, and when

    @property
    def alive(self) -> bool:
        """True while the wake's thread is running (it may have been stopped already)."""
        thread = self._thread
        return thread is not None and thread.is_alive()

    def wake(self) -> None:
        """Start a wake and return at once. Nothing happens while one runs, while a job has the
        scanner, after ``stop``, or when the check before a scan is switched off."""
        if os.environ.get(SKIP_ENV_VAR) == "1":
            return
        with self._changed:
            if self._stop.is_set() or self._waking or self._held:
                return
            thread = threading.Thread(target=self._run, name="fastfoto-wake", daemon=True)
            thread.start()  # it needs the lock to end, so it cannot be done before the next lines
            self._thread, self._waking = thread, True
            self._slow = self._silent = False

    def stop(self) -> None:
        """End a running wake soon, and start no other: the app is closing."""
        self._stop.set()

    def join(self, timeout: float | None = None) -> None:
        thread = self._thread
        if thread is not None:
            thread.join(timeout)

    def contacted(self, device: str) -> None:
        """``device`` has just answered, so it is awake."""
        with self._changed:
            self._last = (device, self._clock())
            self._unanswered = None

    def require_answer(self, cancel: threading.Event) -> None:
        """For a job that holds the scanner and does not check it first: after a wake that got no
        answer, say hello again. The late answer to that wake would otherwise be taken for the
        answer to the job's first command. Raises what ``wake_scanner`` raises."""
        with self._changed:
            device = self._unanswered
        if device is not None and self._wake(device, cancel=cancel, on_slow=lambda: None):
            self.contacted(device)

    @contextmanager
    def hold(
        self, cancel: threading.Event, on_wait: Callable[[], None] | None = None
    ) -> Iterator[None]:
        """Have the scanner to oneself, once a running wake has ended.

        ``on_wait()`` is called once if that wake takes noticeable time. A ``cancel`` ends the wait
        with WakeWaitCancelledError and leaves the wake to finish its exchange with the scanner.
        A wake that ended without an answer raises WakeUnansweredError, so that the same long wait
        is not gone through twice (not with ``FF680W_FORCE_UNSTICK=1``: the check does more then).
        """
        with self._changed:
            waited = self._waking
            while self._waking:
                if cancel.is_set():
                    raise WakeWaitCancelledError("cancelled while the scanner was waking up")
                if self._slow and on_wait is not None:
                    on_wait()
                    on_wait = None
                self._changed.wait(CANCEL_POLL_S)
            if waited and self._silent and os.environ.get(FORCE_ENV_VAR) != "1":
                raise WakeUnansweredError
            self._held = True
        try:
            yield
        finally:
            with self._changed:
                self._held = False

    def _run(self) -> None:
        seconds = None
        try:
            seconds = self._say_hello()
        except Exception as error:  # by its kind only: a message can hold a path
            logger.info("the scanner was not woken (%s)", type(error).__name__)
        try:
            self._report(WakeReport(waking=False, seconds=seconds))
        except Exception:
            logger.exception("the end of the wake could not be reported")
        finally:
            with self._changed:
                self._waking = False
                self._changed.notify_all()

    def _say_hello(self) -> float | None:
        """Wake the scanner unless it is awake; how long that took, None if nothing answered."""
        if not self._safe():
            return None
        device = self._discover().device
        if not precheck_applies(device, os.environ) or self._is_awake(device):
            return None
        began = self._clock()
        try:
            answered = self._wake(device, cancel=self._stop, on_slow=self._on_slow)
        except Exception as error:
            with self._changed:  # it is not asked again at every return to the window
                self._last = (device, self._clock())
                self._silent = isinstance(error, ScannerStuckError)
                self._unanswered = device if self._silent else None
            raise
        if not answered:
            return None
        self.contacted(device)
        seconds = self._clock() - began
        logger.info("start timing: the scanner woke in %.1f s", seconds)
        return seconds

    def _is_awake(self, device: str) -> bool:
        with self._changed:
            last = self._last
        return (
            last is not None and last[0] == device and self._clock() - last[1] < WAKE_AGAIN_AFTER_S
        )

    def _on_slow(self) -> None:
        with self._changed:
            self._slow = True
            self._changed.notify_all()
        self._report(WakeReport(waking=True))
