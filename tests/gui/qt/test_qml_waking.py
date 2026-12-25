"""The large button while the scanner wakes up, one press during it, and the times it took."""

import threading
from pathlib import Path
from typing import Any

import pytest

from tests.gui.qt import require_qt

require_qt()

from PySide6.QtCore import QObject, QPointF, Qt, Signal

from fastfoto_linux.gui.qt.app import watch_return
from fastfoto_linux.gui.waker import WakeReport
from fastfoto_linux.scanner import precheck
from fastfoto_linux.session import SessionResult, StartTiming
from tests.gui.helpers import ScriptedSession, clean_result
from tests.gui.qt import test_power_settings, test_qml
from tests.gui.qt.qt_helpers import child, click, settle, wait_for_layout, wait_until
from tests.gui.test_waker import Hello

pytestmark = pytest.mark.usefixtures("kirigami")
open_window = test_qml.open_window
CLOSE_LIMIT_S = 2.0


@pytest.fixture
def waking(make_bridge: Any, out: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """A bridge whose scanner was found and is still waking up; ``hello.release`` wakes it."""
    monkeypatch.delenv(precheck.SKIP_ENV_VAR, raising=False)
    hello = Hello(hold=True, slow=True)
    session = ScriptedSession(out, photos=1)
    bridge = make_bridge(session=session, wake=hello)
    bridge.checkScanner()
    wait_until(lambda: bridge.waking, "the wake to be shown")
    yield bridge, hello, session
    hello.release.set()


def button(window: Any) -> tuple[str, bool]:
    item = child(window, "scanButton")
    return item.property("text"), item.property("enabled")


def test_the_button_says_waking_and_then_scan(waking: Any, open_window: Any) -> None:
    bridge, hello, _session = waking
    window, warnings = open_window(bridge, settings=False)
    item = child(window, "scanButton")

    def place() -> tuple[float, ...]:
        corner = item.mapToScene(QPointF(0, 0))
        return corner.x(), corner.y(), item.width(), item.height()

    wait_for_layout(window, place)
    before = place()
    assert button(window) == ("Waking scanner…", True)
    assert item.property("implicitWidth") <= item.width()

    hello.release.set()
    wait_until(lambda: not bridge.waking, "the scanner to wake")
    wait_for_layout(window, place)

    assert button(window) == ("Scan", True)
    assert place() == before
    assert warnings == []


def test_one_press_during_the_wake_scans_when_the_scanner_is_ready(
    waking: Any, open_window: Any
) -> None:
    bridge, hello, session = waking
    window, warnings = open_window(bridge, settings=False)

    click(child(window, "scanButton"))
    wait_until(lambda: "wake" in bridge.progressText, "the page to say what it waits for")
    settle()
    assert button(window) == ("Waking scanner…", False)
    assert child(window, "cancelButton").property("visible")
    assert session.requests == []

    hello.release.set()
    wait_until(lambda: bridge.state == "done", "the scan to run by itself")
    assert len(session.requests) == 1
    assert warnings == []


def test_cancel_and_close_do_not_wait_for_the_wake(waking: Any) -> None:
    bridge, hello, _session = waking
    bridge.startScan()
    wait_until(lambda: "wake" in bridge.progressText, "the wait")
    bridge.cancel()
    wait_until(lambda: bridge.state == "cancelled", "the cancel", timeout=CLOSE_LIMIT_S)
    assert hello.running

    closing = threading.Timer(CLOSE_LIMIT_S, hello.release.set)
    closing.start()
    bridge.shutdown()
    closing.cancel()

    assert hello.stopped  # by the shutdown, not by the timer
    assert not bridge.job_alive


class FakeApp(QObject):
    applicationStateChanged = Signal(Qt.ApplicationState)


def test_only_coming_back_to_the_app_is_a_return(qapp: Any) -> None:
    returns: list[int] = []

    class Bridge:
        def windowReturned(self) -> None:
            returns.append(1)

    app = FakeApp()
    undo = watch_return(app, Bridge())
    app.applicationStateChanged.emit(Qt.ApplicationState.ApplicationInactive)
    assert returns == []
    app.applicationStateChanged.emit(Qt.ApplicationState.ApplicationActive)
    assert returns == [1]
    undo()
    app.applicationStateChanged.emit(Qt.ApplicationState.ApplicationActive)
    assert returns == [1]


def test_coming_back_wakes_a_found_scanner(make_bridge: Any, monkeypatch: Any) -> None:
    bridge = make_bridge()
    bridge.checkScanner()
    wait_until(lambda: bridge.canScan, "the scanner")
    woken: list[int] = []
    monkeypatch.setattr(bridge._worker, "wake", lambda: woken.append(1))

    bridge.windowReturned()

    assert woken == [1]


def test_the_settings_page_shows_how_long_the_last_start_took(
    make_bridge: Any, open_window: Any, out: Path
) -> None:
    session = ScriptedSession(
        out,
        photos=1,
        result=SessionResult(
            process=clean_result(out, 1).process, timing=StartTiming(0.12, None, 4.0)
        ),
    )
    bridge = make_bridge(session=session)
    window, warnings = open_window(bridge, settings=False)
    test_power_settings.open_settings(window)
    assert child(window, "startTimesEmpty").property("visible")

    bridge.on_wake(WakeReport(waking=False, seconds=8.21))
    bridge.checkScanner()
    wait_until(lambda: bridge.canScan, "the scanner")
    bridge.startScan()
    wait_until(lambda: bridge.state == "done", "the scan")
    settle()

    texts = [child(window, name).property("text") for name in ("wakeTime", "checkTime")]
    assert texts == ["8.2 s", "0.1 s"]
    assert child(window, "connectTime").property("text") == "Not measured"
    assert child(window, "firstPageTime").property("text") == "4.0 s"
    assert not child(window, "startTimesEmpty").property("visible")
    assert warnings == []
