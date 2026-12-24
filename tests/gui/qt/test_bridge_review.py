"""The review interface exposes edits, naming and debounced autosave to QML."""

import pytest

from tests.gui.qt import require_qt

require_qt()

from fastfoto_linux.gui import reviewside
from fastfoto_linux.gui.review import review_items
from fastfoto_linux.gui.state import Mode
from fastfoto_linux.session import DocumentRawReason, DocumentSessionResult, Stage
from tests.gui.doc_helpers import DocFakeWorker
from tests.gui.qt.qt_helpers import wait_until
from tests.gui.review_helpers import draft


def open_review(make_bridge, out):
    bridge = make_bridge(mode=Mode.DOCUMENTS)
    bridge.controller._worker = DocFakeWorker()
    bridge.controller._disk_check = None
    view = bridge.review
    view.enable()
    bridge.controller.check_scanner()
    bridge.controller.on_scanner(None)
    bridge.controller.start_scan()
    bridge.controller.on_stage(Stage.PROCESSING)
    bridge.controller.on_finished(
        DocumentSessionResult(draft=draft(out), raw_dir=out, raw_reason=DocumentRawReason.REVIEW)
    )
    view.refresh()
    return bridge, view


def test_review_interface_edits_names_and_summary(make_bridge, out, monkeypatch):
    monkeypatch.setattr(reviewside, "save_draft", lambda *args: None)
    bridge, view = open_review(make_bridge, out)
    assert view.active
    assert view.items.rowCount() == 3
    assert view.canSave
    view.toggle(2)
    view.rotate(3, 1)
    view.toggleSplit(3)
    view.setPartName(2, "Other")
    assert view.parts[1]["name"] == "Other"
    assert "2 PDFs" in view.summary
    view.setFlaggedOnly(True)
    assert view.items.rowCount() == 1
    view.focus(3)
    assert view.focusNumber == 3
    assert view.rawRootUrl.endswith("/.raw")
    assert bridge.review is not None


def test_edits_debounce_and_flush_saves_the_latest_snapshot(make_bridge, out, monkeypatch):
    saved = []
    monkeypatch.setattr(reviewside, "save_draft", lambda *args: saved.append(args[0]))
    _bridge, view = open_review(make_bridge, out)
    view.toggle(2)
    view.rotate(3, 1)
    assert saved == []
    assert view.flush()
    assert len(saved) == 1
    assert saved[0].edits[3].quarter_turns == 1
    view.rotate(3, 1)
    wait_until(lambda: len(saved) == 2, "debounced review autosave")
    assert saved[-1].edits[3].quarter_turns == 2


def test_close_flushes_a_pending_review_edit(make_bridge, out, monkeypatch):
    saved = []
    monkeypatch.setattr(reviewside, "save_draft", lambda *args: saved.append(args[0]))
    bridge, view = open_review(make_bridge, out)
    view.rotate(3, 1)
    assert bridge.requestClose()
    assert len(saved) == 1


def test_failed_autosave_vetoes_window_close(make_bridge, out, monkeypatch):
    def fail(*args):
        raise OSError("full")

    monkeypatch.setattr(reviewside, "save_draft", fail)
    bridge, view = open_review(make_bridge, out)
    view.rotate(3, 1)
    assert not bridge.requestClose()
    assert view.active


def count_changes(view) -> list[None]:
    changes: list[None] = []
    view.changed.connect(lambda: changes.append(None))
    return changes


@pytest.mark.parametrize(
    "edit",
    [
        lambda view: view.toggle(2),
        lambda view: view.rotate(3, 1),
        lambda view: view.move(3, 0),
        lambda view: view.toggleSplit(3),
        lambda view: view.setColour(1, "bw"),
        lambda view: view.setCleanup(1, "light"),
        lambda view: view.setDocumentCleanup("light"),
        lambda view: view.setDocumentDespeckle(True),
        lambda view: view.setFlaggedOnly(True),
        lambda view: view.focus(3),
    ],
    ids=[
        "toggle",
        "rotate",
        "move",
        "split",
        "colour",
        "cleanup",
        "all-cleanup",
        "despeckle",
        "flagged",
        "focus",
    ],
)
def test_an_edit_refreshes_the_page_once_with_its_final_state(make_bridge, out, monkeypatch, edit):
    monkeypatch.setattr(reviewside, "save_draft", lambda *args: None)
    _bridge, view = open_review(make_bridge, out)
    before = view._side.state
    changes = count_changes(view)
    edit(view)
    assert len(changes) == 1
    state = view._side.state
    assert state is not before
    shown = tuple(view.items._items)
    assert shown == review_items(state, view._side._settings.colour)


def test_a_change_made_while_an_edit_refreshes_is_shown_too(make_bridge, out, monkeypatch):
    """The window can change the focus while rows go: the page is then read once more at the end."""
    monkeypatch.setattr(reviewside, "save_draft", lambda *args: None)
    _bridge, view = open_review(make_bridge, out)
    nested = []

    def rotate_once(*args):
        if not nested:
            nested.append(True)
            view.rotate(3, 1)

    view.items.rowsRemoved.connect(rotate_once)
    view.setFlaggedOnly(True)
    assert nested
    assert view.items.get(0)["turns"] == 1
    assert view.items.rowCount() == 1


def test_a_refused_edit_still_refreshes_the_page(make_bridge, out, monkeypatch):
    monkeypatch.setattr(reviewside, "save_draft", lambda *args: None)
    bridge, view = open_review(make_bridge, out)
    changes = count_changes(view)
    view.setColour(1, "no-such-mode")
    assert changes
    assert bridge.controller.banner.kind == "error"


def test_an_edit_that_tells_nobody_still_refreshes_the_page(make_bridge, out, monkeypatch):
    monkeypatch.setattr(reviewside, "save_draft", lambda *args: None)
    bridge, view = open_review(make_bridge, out)
    monkeypatch.setattr(bridge.controller, "notify", lambda: None)
    view.rotate(3, 1)
    assert view.items.get(2)["turns"] == 1
