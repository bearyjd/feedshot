"""Helpers for driving the bridge and the QML window in tests."""

import time
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QCoreApplication, QEvent, QMetaObject, QObject, QPointF
from PySide6.QtTest import QSignalSpy

WAIT = 10.0
QUIET_FRAMES = 3


def wait_until(predicate: Callable[[], object], what: str, timeout: float = WAIT) -> None:
    """Run the event loop until ``predicate`` is true; fail with ``what`` after ``timeout``."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        QCoreApplication.processEvents()
        if predicate():
            return
        time.sleep(0.005)
    raise AssertionError(f"timed out waiting for {what}")


def settle() -> None:
    """Deliver everything already queued, including deferred deletes."""
    for _ in range(3):
        QCoreApplication.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def wait_for_frame(window: Any) -> None:
    """Render one more frame: Qt Quick moves the items of a layout only when it prepares one."""
    frames = QSignalSpy(window.frameSwapped)
    window.update()
    wait_until(lambda: frames.count() > 0, "the window to render a frame")


def wait_for_layout(window: Any, measure: Callable[[], object]) -> None:
    """Render frames until ``measure()`` is the same after ``QUIET_FRAMES`` of them in a row.

    ``settle()`` is not enough before reading a position: the event queue can be empty while a
    layout still waits for the next frame, and a frame can start another round (Kirigami's
    FormLayout answers a new width with a timer).
    """
    quiet = 0
    last = measure()
    deadline = time.monotonic() + WAIT
    while quiet < QUIET_FRAMES:
        assert time.monotonic() < deadline, "timed out waiting for the layout to come to rest"
        wait_for_frame(window)
        settle()
        now = measure()
        quiet = quiet + 1 if now == last else 0
        last = now


def child(root: QObject, name: str) -> Any:
    found = root.findChild(QObject, name)
    assert found is not None, f"no QML object named {name!r}"
    return found


def invoke(item: QObject, method: str) -> None:
    """Call a slot or invokable of a QML object, like ``click()`` or ``accept()``."""
    assert QMetaObject.invokeMethod(item, method)


def click(button: QObject) -> None:
    invoke(button, "click")


def show_settings(window: Any) -> None:
    """Open the folded-away settings of both forms and wait until they have their places."""
    for form in ("photosForm", "documentsForm"):
        child(window, form).setProperty("settingsShown", True)
    names = ("folderField", "keepOriginalBox", "docBothSidesBox", "docKeepBlankBox")

    def places() -> list[tuple[float, float]]:
        corners = [child(window, name).mapToScene(QPointF(0, 0)) for name in names]
        return [(corner.x(), corner.y()) for corner in corners]

    wait_for_layout(window, places)
