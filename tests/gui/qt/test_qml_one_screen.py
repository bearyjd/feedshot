"""One screen from the scan to the saved file: the next step stays under the hand."""

from pathlib import Path
from typing import Any

import pytest

from tests.gui.qt import require_qt

require_qt()

from PIL import Image
from PySide6.QtCore import QPointF, Qt, QUrl
from PySide6.QtTest import QTest

from fastfoto_linux.session import DocumentSessionResult
from tests.gui.doc_helpers import ScriptedDocumentSession
from tests.gui.qt import test_qml_documents, test_qml_review_window
from tests.gui.qt.qt_helpers import child, click, invoke, settle, wait_for_layout, wait_until

pytestmark = pytest.mark.usefixtures("kirigami", "ocrmypdf_comes_with_the_app")
open_window = test_qml_documents.open_window
make_doc_bridge = test_qml_documents.make_doc_bridge
review_window = test_qml_review_window.review_window
PRIMARY = ("scanButton", "reviewSaveButton")


def shown(window: Any, name: str) -> bool:
    return bool(child(window, name).isVisible())


def primary(window: Any) -> tuple[Any, tuple[float, ...]]:
    """The large button there is now, and where it is; there must be exactly one."""
    (button,) = [child(window, name) for name in PRIMARY if shown(window, name)]
    corner = button.mapToScene(QPointF(0, 0))
    return button, (corner.x(), corner.y(), button.width(), button.height())


def at_rest(window: Any) -> tuple[float, ...]:
    """Where the large button is once the layout has come to rest."""
    wait_for_layout(window, lambda: primary(window)[1])
    return primary(window)[1]


def press(window: Any, key: Qt.Key) -> None:
    QTest.keyClick(window, key)
    settle()


def saved(bridge: Any, out: Path, source: Any) -> None:
    bridge.controller.on_finished(test_qml_review_window.saved_result(out, source))
    settle()


def test_the_next_step_is_in_the_same_place_in_every_step(review_window, out) -> None:
    window, bridge, _worker, source, warnings = review_window
    places = [at_rest(window)]
    bridge.review.focus(3)
    places.append(at_rest(window))  # with a question above it
    bridge.review.save()
    places.append(at_rest(window))  # while saving
    saved(bridge, out, source)
    places.append(at_rest(window))  # saved, with the message and the list of PDFs
    assert len(set(places)) == 1, places
    assert primary(window)[0].property("text") == "Scan next"
    assert warnings == []


def test_a_page_to_check_takes_delete_and_enter(review_window) -> None:
    window, bridge, worker, _source, warnings = review_window
    bridge.review.focus(3)
    invoke(child(window, "reviewGrid"), "forceActiveFocus")
    settle()
    question = child(window, "reviewQuestion")
    assert question.property("text") == "Page 3: Only a few marks. Keep it?"
    press(window, Qt.Key.Key_Delete)
    assert question.property("text") == "Page 3 is removed."
    assert bridge.review.toCheck == 0
    press(window, Qt.Key.Key_Return)
    assert worker.names[-1] == "write"
    assert warnings == []


def test_the_keep_and_remove_buttons_answer_the_question(review_window) -> None:
    window, bridge, _worker, _source, _warnings = review_window
    bridge.review.focus(3)
    settle()
    click(child(window, "reviewKeepButton"))
    settle()
    assert bridge.review.toCheck == 0
    assert child(window, "reviewQuestion").property("text") == "Page 3 is kept."
    assert not child(window, "reviewKeepButton").property("enabled")
    click(child(window, "reviewRemoveButton"))
    settle()
    assert child(window, "reviewQuestion").property("text") == "Page 3 is removed."


def test_the_keyboard_is_on_the_pages_when_they_need_a_look(review_window) -> None:
    window, _bridge, _worker, _source, _warnings = review_window
    wait_until(lambda: child(window, "reviewGrid").property("activeFocus"), "the focus")


def test_a_finished_preview_does_not_disturb_the_typing_of_a_name(review_window) -> None:
    window, bridge, _worker, source, _warnings = review_window
    field = (
        window.findChild(object, "reviewPartName")
        or test_qml_documents.named_items(child(window, "reviewPanel"), "reviewPartName")[0]
    )
    invoke(field, "forceActiveFocus")
    QTest.keyClick(window, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    press(window, Qt.Key.Key_L)
    preview = source.raw_dir / "previews" / "page-0001.jpg"
    preview.parent.mkdir(exist_ok=True)
    Image.new("RGB", (40, 80), "white").save(preview)
    draft = bridge.controller.review.state.draft
    bridge.controller.review.preview_ready((draft, 1, preview, ""))
    settle()
    press(window, Qt.Key.Key_E)
    assert field.property("activeFocus") and field.property("text") == "le"
    press(window, Qt.Key.Key_Return)
    assert bridge.controller.review.state.draft.part_names[1] == "le"


def test_saved_pages_can_be_looked_at_and_edited_again(review_window, out) -> None:
    window, bridge, worker, source, warnings = review_window
    bridge.review.save()
    saved(bridge, out, source)
    assert shown(window, "reviewPageView") and shown(window, "documentsList")
    child(window, "reviewGrid").setProperty("currentIndex", 1)
    settle()
    assert worker.names[-1] == "preview" and bridge.review.focusNumber == 2
    assert not child(window, "reviewRotateButton").isEnabled()
    before = bridge.controller.review.state.draft
    invoke(child(window, "reviewGrid"), "forceActiveFocus")
    press(window, Qt.Key.Key_Delete)
    assert bridge.controller.review.state.draft is before, "a saved page is only looked at"
    click(child(window, "reviewAgainButton"))
    settle()
    assert bridge.review.active and "analyse" not in worker.names
    assert child(window, "reviewRotateButton").isEnabled()
    assert warnings == []


def test_the_settings_are_one_line_until_they_are_wanted(make_doc_bridge, open_window) -> None:
    bridge = make_doc_bridge()
    window, _ = open_window(bridge, settings=False)
    assert child(window, "docSettingsLabel").property("text") == (
        "Colour · 300 dpi · both sides · searchable"
    )
    assert not shown(window, "docColourBox") and not shown(window, "docFolderField")
    click(child(window, "docChangeButton"))
    settle()
    assert shown(window, "docColourBox") and shown(window, "docAutoSaveBox")
    click(child(window, "docAutoSaveBox"))
    settle()
    assert bridge.controller.document_form.auto_save is False


@pytest.mark.parametrize(
    ("mode", "folder"), [("photos", "folderField"), ("documents", "docFolderField")]
)
def test_a_setting_that_stops_the_scan_shows_itself(
    make_doc_bridge, open_window, mode, folder
) -> None:
    bridge = make_doc_bridge(mode=mode)
    window, _ = open_window(bridge, settings=False)
    assert not shown(window, folder)
    bridge.setField("output_folder", "relative/folder")
    settle()
    assert shown(window, folder)


def test_enter_in_the_name_starts_the_scan(make_doc_bridge, open_window, out) -> None:
    session = ScriptedDocumentSession(out, hold=True)
    bridge = make_doc_bridge(session=session)
    window, _ = open_window(bridge, settings=False)
    test_qml_documents.ready(bridge)
    wait_until(lambda: child(window, "docNameField").property("activeFocus"), "the name field")
    press(window, Qt.Key.Key_L)
    press(window, Qt.Key.Key_Return)
    wait_until(lambda: bridge.canCancel, "the scan to start")
    settle()
    assert session.requests[0].settings.name == "l"
    assert primary(window)[0].property("text") in {"Scanning…", "Working…"}
    assert shown(window, "cancelButton")
    session.release.set()
    wait_until(lambda: bridge.state == "done", "the scan to end")


def test_the_newest_photo_is_shown_large_until_an_older_one_is_chosen(
    make_doc_bridge, open_window
) -> None:
    bridge = make_doc_bridge(mode="photos")
    window, _ = open_window(bridge, settings=False)
    test_qml_documents.ready(bridge)
    place = at_rest(window)
    bridge.startScan()
    wait_until(lambda: bridge.state == "done", "the scan to end")
    wait_for_layout(window, lambda: primary(window)[1])
    strip, large = child(window, "photosGrid"), child(window, "photoLargeImage")
    assert strip.property("currentIndex") == strip.property("count") - 1 == 2
    assert large.property("source") == QUrl(bridge.photos.get(2)["frontUrl"])
    strip.setProperty("currentIndex", 0)
    settle()
    assert large.property("source") == QUrl(bridge.photos.get(0)["frontUrl"])
    assert shown(window, "photoLargeBack")
    assert primary(window)[1] == place
    assert bridge.photos.get(9) == {}


def test_the_narrowest_window_keeps_room_for_the_page(review_window) -> None:
    window, _bridge, _worker, _source, _warnings = review_window
    window.setWidth(window.property("minimumWidth"))
    view = child(window, "reviewPageView")
    wait_for_layout(window, view.width)
    assert view.width() >= 0.35 * window.width()


def test_cancel_returns_to_the_review_with_the_pages(review_window) -> None:
    window, bridge, _worker, _source, _warnings = review_window
    bridge.review.save()
    settle()
    assert shown(window, "cancelButton") and shown(window, "reviewPageView")
    click(child(window, "cancelButton"))
    bridge.controller.on_finished(DocumentSessionResult(cancelled=True))
    settle()
    assert shown(window, "reviewSaveButton") and not shown(window, "cancelButton")
