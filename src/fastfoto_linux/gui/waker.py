"""Not written yet: the early wake of the scanner."""

import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from fastfoto_linux.scanner import ScanTarget
from fastfoto_linux.scanner.precheck import wake_scanner

WAKE_AGAIN_AFTER_S = 0.0


@dataclass(frozen=True)
class WakeReport:
    waking: bool
    seconds: float | None = None


class Waker:
    def __init__(
        self,
        report: Callable[[WakeReport], None],
        discover: Callable[[], ScanTarget],
        *,
        wake: Callable[..., bool] | None = None,
        safe: Callable[[], bool] = lambda: True,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._wake = wake or wake_scanner

    alive = False

    def wake(self) -> None: ...
    def stop(self) -> None: ...
    def join(self, timeout: float | None = None) -> None: ...
    def contacted(self, device: str) -> None: ...

    @contextmanager
    def hold(
        self, cancel: threading.Event, on_wait: Callable[[], None] | None = None
    ) -> Iterator[None]:
        yield
