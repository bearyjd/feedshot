"""The waker: an early hello on its own thread, never at the same time as a scanner job."""

import threading
import time
from collections.abc import Callable
from typing import Any

import pytest

from fastfoto_linux.gui.waker import WAKE_AGAIN_AFTER_S, Waker, WakeReport
from fastfoto_linux.scanner import ScanCancelledError, ScannerStuckError, ScanTarget, precheck
from tests.cli.fakes import DEVICE

WAIT = 5.0
NET_DEVICE = "epsonds:net:203.0.113.7"


@pytest.fixture(autouse=True)
def check_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """The waker is on here; every test hands it a fake hello."""
    monkeypatch.delenv(precheck.SKIP_ENV_VAR, raising=False)


class Hello:
    """Stands in for ``wake_scanner``: waits for ``release`` when it is asked to hold."""

    def __init__(self, *, hold: bool = False, slow: bool = False, error: Any = None) -> None:
        self.hold, self.slow, self.error = hold, slow, error
        self.devices: list[str] = []
        self.entered, self.release = threading.Event(), threading.Event()
        self.running = False
        self.stopped = False

    def __call__(self, device: str, *, cancel: threading.Event, on_slow: Callable[[], None]):
        self.devices.append(device)
        self.running = True
        if self.slow:
            on_slow()
        self.entered.set()
        try:
            while self.hold and not self.release.is_set():
                if cancel.wait(0.005):
                    self.stopped = True
                    raise ScanCancelledError("stopped")
            if self.error is not None:
                raise self.error
        finally:
            self.running = False
        return True


class Setup:
    def __init__(self, hello: Hello) -> None:
        self.hello = hello
        self.reports: list[WakeReport] = []
        self.now = 1000.0
        self.device = DEVICE
        self.safe = True
        self.waker = Waker(
            self.reports.append,
            lambda: ScanTarget(device=self.device),
            wake=hello,
            safe=lambda: self.safe,
            clock=lambda: self.now,
        )

    def wake(self) -> None:
        self.waker.wake()
        self.waker.join(WAIT)
        assert not self.waker.alive


def test_a_wake_says_hello_and_reports_how_long_it_took() -> None:
    setup = Setup(Hello())

    setup.wake()

    assert setup.hello.devices == [DEVICE]
    assert setup.reports == [WakeReport(waking=False, seconds=0.0)]


def test_a_slow_wake_is_reported_while_it_runs() -> None:
    setup = Setup(Hello(slow=True))

    setup.wake()

    assert [report.waking for report in setup.reports] == [True, False]


def test_a_wake_that_fails_is_quiet_and_has_no_time() -> None:
    setup = Setup(Hello(slow=True, error=ScannerStuckError()))

    setup.wake()

    assert setup.reports[-1] == WakeReport(waking=False, seconds=None)


@pytest.mark.parametrize("error", [None, ScannerStuckError()], ids=["answered", "silent"])
def test_it_is_not_woken_again_until_a_minute_later(error: Any) -> None:
    setup = Setup(Hello(error=error))
    setup.wake()

    setup.now += WAKE_AGAIN_AFTER_S - 1
    setup.wake()
    assert len(setup.hello.devices) == 1

    setup.now += 2
    setup.wake()
    assert len(setup.hello.devices) == 2


def test_the_shortest_sleep_timer_is_a_minute() -> None:
    assert WAKE_AGAIN_AFTER_S == 60


def test_a_scan_that_just_ended_counts_as_contact() -> None:
    setup = Setup(Hello())
    setup.waker.contacted(DEVICE)

    setup.wake()

    assert setup.hello.devices == []


def test_a_scanner_with_a_new_address_is_woken_at_once() -> None:
    setup = Setup(Hello())
    setup.wake()
    setup.device = "epsonds:libusb:001:009"  # it was switched off and on

    setup.wake()

    assert setup.hello.devices[-1] == setup.device


def test_nothing_is_woken_when_it_is_not_safe_or_not_on_usb() -> None:
    setup = Setup(Hello())
    setup.safe = False
    setup.wake()
    setup.safe, setup.device = True, NET_DEVICE
    setup.wake()

    assert setup.hello.devices == []


def test_the_environment_switches_the_wake_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(precheck.SKIP_ENV_VAR, "1")
    setup = Setup(Hello())

    setup.wake()

    assert setup.hello.devices == []
    assert setup.reports == []


# --- a wake and a job ---------------------------------------------------------------------------


def in_thread(action: Callable[[], None]) -> threading.Thread:
    thread = threading.Thread(target=action, daemon=True)
    thread.start()
    return thread


def test_a_job_waits_for_the_wake_to_end_and_says_so_when_it_is_slow() -> None:
    setup = Setup(Hello(hold=True, slow=True))
    overlaps: list[bool] = []
    told = threading.Event()
    setup.waker.wake()
    assert setup.hello.entered.wait(WAIT)

    def job() -> None:
        with setup.waker.hold(threading.Event(), told.set):
            overlaps.append(setup.hello.running)

    thread = in_thread(job)
    assert told.wait(WAIT)
    assert overlaps == []
    setup.hello.release.set()
    thread.join(WAIT)

    assert overlaps == [False]


def test_a_job_does_not_say_it_waits_for_a_wake_that_is_quick() -> None:
    setup = Setup(Hello(hold=True))
    told: list[int] = []
    setup.waker.wake()
    assert setup.hello.entered.wait(WAIT)

    def job() -> None:
        with setup.waker.hold(threading.Event(), lambda: told.append(1)):
            pass

    thread = in_thread(job)
    setup.hello.release.set()
    thread.join(WAIT)

    assert told == []


def test_no_wake_starts_while_a_job_has_the_scanner() -> None:
    setup = Setup(Hello())

    with setup.waker.hold(threading.Event()):
        setup.wake()
        assert setup.hello.devices == []

    setup.wake()
    assert setup.hello.devices == [DEVICE]


def test_the_scanner_is_free_again_after_a_job_that_failed() -> None:
    setup = Setup(Hello())

    with pytest.raises(RuntimeError), setup.waker.hold(threading.Event()):
        raise RuntimeError("the job broke")

    setup.wake()
    assert setup.hello.devices == [DEVICE]


def test_a_cancel_ends_the_wait_and_lets_the_wake_finish() -> None:
    setup = Setup(Hello(hold=True, slow=True))
    cancel = threading.Event()
    setup.waker.wake()
    assert setup.hello.entered.wait(WAIT)
    cancel.set()

    began = time.monotonic()
    with pytest.raises(ScanCancelledError), setup.waker.hold(cancel):
        pytest.fail("the job must not run")

    assert time.monotonic() - began < 1.0
    assert setup.hello.running  # not cut off in the middle of its exchange
    setup.hello.release.set()
    setup.waker.join(WAIT)
    assert not setup.hello.stopped


def test_an_earlier_silence_is_not_held_against_a_later_job() -> None:
    """The click that brings the window back is often the one on Scan: the wake it starts asks
    nothing within the minute, and the scan must then ask for itself."""
    setup = Setup(Hello(error=ScannerStuckError()))
    setup.wake()
    looking, go_on = threading.Event(), threading.Event()

    def slow_discover() -> ScanTarget:
        looking.set()
        assert go_on.wait(WAIT)
        return ScanTarget(device=DEVICE)

    setup.waker._discover = slow_discover
    ran: list[int] = []
    setup.waker.wake()
    assert looking.wait(WAIT)

    def job() -> None:
        with setup.waker.hold(threading.Event()):
            ran.append(1)

    thread = in_thread(job)
    time.sleep(0.05)  # let the job begin to wait for the wake
    go_on.set()
    thread.join(WAIT)

    assert ran == [1]
    assert len(setup.hello.devices) == 1


def test_stop_ends_a_running_wake_and_allows_no_other() -> None:
    setup = Setup(Hello(hold=True))
    setup.waker.wake()
    assert setup.hello.entered.wait(WAIT)

    setup.waker.stop()
    setup.waker.join(1.0)
    assert not setup.waker.alive
    assert setup.hello.stopped

    setup.wake()
    assert len(setup.hello.devices) == 1


def test_a_wake_and_jobs_that_race_never_overlap() -> None:
    using: list[str] = []
    clashes: list[list[str]] = []
    now = iter(range(0, 10_000_000, 1000))

    def use(name: str) -> None:
        using.append(name)
        time.sleep(0.0005)
        if len(using) > 1:
            clashes.append(list(using))
        using.remove(name)

    def hello(device: str, **_options: Any) -> bool:
        use("wake")
        return True

    waker = Waker(
        lambda _report: None,
        lambda: ScanTarget(device=DEVICE),
        wake=hello,
        safe=lambda: True,
        clock=lambda: float(next(now)),
    )

    def job() -> None:
        for _ in range(100):
            with waker.hold(threading.Event()):
                use("job")

    thread = in_thread(job)
    while thread.is_alive():
        waker.wake()
    waker.join(WAIT)

    assert clashes == []
