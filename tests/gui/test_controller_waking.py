"""The scan page while the scanner wakes up: the button's state, an early press, the times."""

from pathlib import Path

import pytest

from fastfoto_linux.gui.form import ScanForm
from fastfoto_linux.gui.state import State
from fastfoto_linux.gui.waker import WakeReport
from fastfoto_linux.scanner import ScannerNotFoundError
from fastfoto_linux.session import DocumentSessionResult, SessionResult, Stage, StartTiming
from tests.gui.test_controller import Page

WAITING = "Waiting for the scanner to wake…"
WAKING, AWAKE = WakeReport(waking=True), WakeReport(waking=False, seconds=8.2)


@pytest.fixture
def page(out: Path) -> Page:
    return Page(ScanForm(output_folder=str(out)), [])


def test_the_page_shows_a_wake_and_scan_can_be_pressed_during_it(page: Page) -> None:
    controller = page.ready()
    assert not controller.waking

    controller.on_wake(WAKING)
    assert controller.waking
    assert controller.can_scan
    assert not controller.busy

    controller.on_wake(AWAKE)
    assert not controller.waking


def test_a_failed_wake_shows_no_banner_and_leaves_the_scanner_found(page: Page) -> None:
    controller = page.ready()
    controller.on_wake(WAKING)

    controller.on_wake(WakeReport(waking=False))

    assert controller.banner is None
    assert controller.can_scan
    assert controller.state is State.READY


def test_an_early_press_says_what_it_waits_for_until_the_scan_begins(page: Page) -> None:
    controller = page.ready()
    controller.on_wake(WAKING)
    controller.start_scan()

    controller.on_stage(Stage.WAITING)
    assert controller.state is State.SCANNING
    assert controller.progress_text == WAITING
    assert controller.waking

    controller.on_wake(AWAKE)
    controller.on_stage(Stage.CHECKING)
    assert controller.progress_text == "Checking the scanner…"
    assert not controller.waking

    controller.on_stage(Stage.SCANNING)
    assert controller.progress_text == "Scanning page 1"


def test_cancelling_an_early_press_says_cancelling(page: Page) -> None:
    controller = page.scanning()
    controller.on_stage(Stage.WAITING)

    controller.cancel()

    assert controller.progress_text == "Cancelling…"
    assert not controller.waking


def test_coming_back_to_the_window_wakes_a_scanner_that_was_found(page: Page) -> None:
    controller = page.ready()

    controller.window_returned()

    assert page.worker.names[-1] == "wake"


def test_coming_back_wakes_nothing_before_a_scanner_was_found(page: Page) -> None:
    controller = page.controller
    controller.window_returned()
    controller.check_scanner()
    controller.window_returned()
    controller.on_scanner(ScannerNotFoundError("none"))
    controller.window_returned()

    assert "wake" not in page.worker.names


def test_the_times_of_the_last_start_are_kept(page: Page) -> None:
    controller = page.ready()
    assert controller.start_times.wake_s is None
    controller.on_wake(AWAKE)
    controller.start_scan()

    controller.on_finished(SessionResult(timing=StartTiming(0.1, 1.5, 4.0), cancelled=True))

    times = controller.start_times
    assert (times.wake_s, times.check_s, times.connect_s, times.first_page_s) == (
        8.2,
        0.1,
        1.5,
        4.0,
    )


def test_a_result_without_times_keeps_the_ones_there_are(page: Page) -> None:
    controller = page.scanning()
    controller.on_finished(SessionResult(timing=StartTiming(0.1, 1.5, 4.0), cancelled=True))
    controller.start_scan()

    controller.on_finished(DocumentSessionResult(cancelled=True))

    assert controller.start_times.first_page_s == 4.0
