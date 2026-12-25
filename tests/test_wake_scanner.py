"""``wake_scanner``: the early hello, which must never do more than say hello and goodbye."""

import contextlib
import threading
from collections.abc import Callable, Iterator
from typing import Any

import pytest

from fastfoto_linux.scanner import precheck, recovery, unclean
from fastfoto_linux.scanner.errors import (
    ScanCancelledError,
    ScannerInUseError,
    ScannerStuckError,
)
from fastfoto_linux.scanner.libusb import LibusbUnavailableError
from fastfoto_linux.scanner.power_types import PowerSettingsError
from fastfoto_linux.scanner.unstick import FIN, HELLO
from tests.gui.power_helpers import SCANNER
from tests.unstick_fakes import FakeClock, FakeScanner, cancel_after_reads

DEVICE = "epsonds:libusb:001:004"
SLEEPY_S = 12.0


@pytest.fixture(autouse=True)
def check_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(precheck.SKIP_ENV_VAR, raising=False)


def opener_for(scanner: FakeScanner) -> Callable[..., Any]:
    @contextlib.contextmanager
    def opener(bus: int, address: int) -> Iterator[FakeScanner]:
        yield scanner

    return opener


def failing_opener(error: Exception) -> Callable[..., Any]:
    @contextlib.contextmanager
    def opener(bus: int, address: int) -> Iterator[FakeScanner]:
        raise error
        yield  # pragma: no cover

    return opener


def never(*args: Any) -> Any:
    raise AssertionError("the scanner must not be opened")


def wake(scanner: FakeScanner, *, env: dict[str, str] | None = None, **options: Any) -> bool:
    return precheck.wake_scanner(
        DEVICE, env=env or {}, opener=opener_for(scanner), clock=scanner.clock, **options
    )


def test_a_sleeping_scanner_is_woken_with_a_hello_and_a_goodbye_only() -> None:
    scanner = FakeScanner(FakeClock(), refuse_out_until_s=SLEEPY_S)

    assert wake(scanner) is True

    assert scanner.stream == HELLO + FIN  # nothing that could move paper
    assert scanner.clock.now >= SLEEPY_S


def test_a_slow_wake_is_told_after_half_a_second_once() -> None:
    told: list[float] = []
    scanner = FakeScanner(FakeClock(), reply_after_s=SLEEPY_S)

    wake(scanner, on_slow=lambda: told.append(scanner.clock.now))

    assert len(told) == 1
    assert 0.5 <= told[0] <= 1.0


def test_an_awake_scanner_tells_nothing() -> None:
    told: list[int] = []

    assert wake(FakeScanner(FakeClock()), on_slow=lambda: told.append(1)) is True

    assert told == []


@pytest.mark.parametrize("env", [{}, {precheck.FORCE_ENV_VAR: "1"}], ids=["plain", "forced"])
def test_a_silent_scanner_never_gets_filler_from_a_wake(env: dict[str, str]) -> None:
    scanner = FakeScanner(FakeClock(), swallow=None)

    with pytest.raises(ScannerStuckError):
        wake(scanner, env=env)

    assert scanner.stream == HELLO


def test_a_scanner_our_last_scan_left_stuck_is_left_to_the_check_before_a_scan() -> None:
    unclean.mark(1, 4)

    assert precheck.wake_scanner(DEVICE, env={}, opener=never) is False

    assert unclean.is_marked(1, 4)  # the evidence that check needs is still there


def test_a_pending_settings_recovery_forbids_a_wake() -> None:
    recovery.begin(SCANNER)
    device = SCANNER.sane_usb_device_name()

    with pytest.raises(PowerSettingsError):
        precheck.wake_scanner(device, env={}, opener=never)


@pytest.mark.parametrize(
    ("device", "env"),
    [("epsonds:net:203.0.113.7", {}), (DEVICE, {precheck.SKIP_ENV_VAR: "1"})],
    ids=["network", "switched-off"],
)
def test_where_the_check_does_not_apply_nothing_is_woken(device: str, env: dict[str, str]) -> None:
    assert precheck.wake_scanner(device, env=env, opener=never) is False


def test_without_libusb_nothing_is_woken_and_nothing_is_raised() -> None:
    opener = failing_opener(LibusbUnavailableError("no libusb"))

    assert precheck.wake_scanner(DEVICE, env={}, opener=opener) is False


def test_a_scanner_in_use_is_reported_to_the_caller() -> None:
    with pytest.raises(ScannerInUseError):
        precheck.wake_scanner(DEVICE, env={}, opener=failing_opener(ScannerInUseError()))


def test_a_stop_before_the_hello_was_taken_leaves_at_once() -> None:
    cancel = threading.Event()
    scanner = FakeScanner(FakeClock(), refuse_out_until_s=SLEEPY_S)
    scanner.on_write = lambda fake: cancel.set() if fake.write_attempts > 1 else None

    with pytest.raises(ScanCancelledError):
        wake(scanner, cancel=cancel)

    assert scanner.stream == b""
    assert scanner.clock.now < 1.0


def test_a_stop_after_the_hello_still_says_goodbye_when_the_scanner_answers_soon() -> None:
    cancel = threading.Event()
    scanner = FakeScanner(FakeClock(), reply_after_s=1.0)
    scanner.on_read = cancel_after_reads(3, cancel)

    with pytest.raises(ScanCancelledError):
        wake(scanner, cancel=cancel)

    assert scanner.stream == HELLO + FIN  # no session is left open
    assert scanner.unread == 0


def test_a_stop_does_not_wait_long_for_a_scanner_that_stays_silent() -> None:
    cancel = threading.Event()
    scanner = FakeScanner(FakeClock(), swallow=None)
    scanner.on_read = cancel_after_reads(2, cancel)

    with pytest.raises(ScanCancelledError):
        wake(scanner, cancel=cancel)

    assert scanner.stream == HELLO
    assert scanner.clock.now < 2.0
