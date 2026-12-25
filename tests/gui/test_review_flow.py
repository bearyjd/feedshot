"""One screen from scan to save: what is asked, what saves by itself, and what waits its turn."""

import os
from dataclasses import replace

import pytest

from fastfoto_linux.documents.draft import Flag
from fastfoto_linux.gui import reviewside
from fastfoto_linux.gui.docform import DocumentForm
from fastfoto_linux.gui.review import ReviewState, review_items, review_summary
from fastfoto_linux.gui.reviewside import ReviewSide
from fastfoto_linux.gui.state import ActionBlockedError, State
from fastfoto_linux.session import DocumentRawReason, DocumentSessionResult
from tests.gui.doc_helpers import clean_document
from tests.gui.review_helpers import draft
from tests.gui.test_controller_documents import Page


def pages(folder, *flagged, blank=(2,)):
    """The three synthetic pages, with a flag on each number of ``flagged``."""
    source = draft(folder)
    return replace(
        source,
        pages=tuple(
            replace(
                page,
                blank=page.number in blank,
                flags=frozenset({Flag.FEW_MARKS}) if page.number in flagged else frozenset(),
            )
            for page in source.pages
        ),
    )


def scanned(out, source, monkeypatch, *, auto_save=True, kept=False):
    """A scan of ``source`` that has just been analysed."""
    monkeypatch.setattr(reviewside, "save_draft", lambda *args: None)
    for page in source.pages:
        path = out / page.name
        path.write_bytes(b"synthetic!")
        os.utime(path, ns=(1, 1))
    page = Page(out)
    controller = page.processing()
    side = controller.review
    side.enable()
    controller.set_document_field("auto_save", auto_save)
    if kept:
        controller.set_result(DocumentSessionResult(raw_dir=out, cancelled=True))
    page.worker.write_draft = lambda *args: page.worker.calls.append(("write", args))
    page.worker.preview_page = lambda *args: page.worker.calls.append(("preview", args))
    controller.on_finished(
        DocumentSessionResult(draft=source, raw_dir=out, raw_reason=DocumentRawReason.REVIEW)
    )
    return side, page


# -- which pages are asked about --------------------------------------------------------------


def test_only_flagged_pages_that_stay_in_the_pdf_need_a_look(out):
    state = ReviewState(pages(out, 2, 3))
    assert state.to_check == (3,)  # page 2 is left out: its flag only explains why
    assert [item.to_check for item in review_items(state)] == [False, False, True]
    assert "1 to check" in review_summary(state)


def test_keeping_a_page_answers_the_question_and_goes_to_the_next(out):
    state = ReviewState(pages(out, 1, 3), focus=1).keep(1)
    assert (state.focus, state.to_check) == (3, (3,))
    state = state.keep(3)
    assert (state.focus, state.to_check) == (3, ())


def test_removing_a_page_answers_the_question_and_goes_to_the_next(out):
    state = ReviewState(pages(out, 1, 3), focus=1).remove(1)
    assert not state.draft.is_included(state.draft.pages[0])
    assert (state.focus, state.to_check) == (3, (3,))


def test_the_next_page_to_check_wraps_round_to_an_earlier_one(out):
    assert ReviewState(pages(out, 1, 3), focus=3).keep(3).focus == 1


def test_removing_a_page_nobody_asked_about_stays_on_it(out):
    state = ReviewState(pages(out, 3), focus=1).remove(1)
    assert state.focus == 1


def test_keeping_a_page_left_out_brings_it_back(out):
    state = ReviewState(pages(out), focus=2).keep(2)
    assert state.draft.is_included(state.draft.pages[1])


def test_keep_and_remove_refuse_a_page_that_does_not_exist(out):
    for operation in ("keep", "remove"):
        with pytest.raises(ValueError, match="does not exist"):
            getattr(ReviewState(pages(out)), operation)(9)


# -- after a scan -----------------------------------------------------------------------------


def test_a_scan_with_nothing_to_check_is_saved_without_a_question(out, monkeypatch):
    side, page = scanned(out, pages(out, 2), monkeypatch)
    assert page.worker.names[-1] == "write"
    assert page.controller.state is State.PROCESSING
    assert side.shown and not side.active
    page.controller.on_finished(clean_document(out))
    assert page.controller.state is State.DONE
    assert side.shown and side.can_reopen and side.can_delete_originals


def test_a_scan_with_a_page_to_check_opens_on_that_page(out, monkeypatch):
    side, page = scanned(out, pages(out, 3), monkeypatch)
    assert page.controller.state is State.REVIEWING
    assert side.state.focus == 3
    assert "write" not in page.worker.names


def test_the_automatic_save_can_be_turned_off(out, monkeypatch):
    side, page = scanned(out, pages(out), monkeypatch, auto_save=False)
    assert side.active and "write" not in page.worker.names
    assert DocumentForm().auto_save is True


def test_part_of_a_stack_is_never_saved_without_a_question(out, monkeypatch):
    side, page = scanned(out, pages(out), monkeypatch, kept=True)
    assert side.active and "write" not in page.worker.names


def test_a_past_scan_is_never_saved_without_a_question(out, monkeypatch):
    side, page = scanned(out, pages(out, 3), monkeypatch)
    page.worker.analyse_folder = lambda *args: None
    side.open_folder(out)
    page.controller.on_finished(DocumentSessionResult(draft=pages(out), raw_dir=out))
    assert side.active and "write" not in page.worker.names


def test_a_stack_of_blank_pages_opens_the_review(out, monkeypatch):
    side, page = scanned(out, pages(out, blank=(1, 2, 3)), monkeypatch)
    assert side.active and not side.can_save and "write" not in page.worker.names


def test_an_automatic_save_that_cannot_start_opens_the_review(out, monkeypatch):
    source = pages(out)
    monkeypatch.setattr(ReviewSide, "flush", lambda self: False)
    side, page = scanned(out, source, monkeypatch)
    assert side.active and "write" not in page.worker.names


def test_an_automatic_save_that_fails_opens_the_review_with_the_reason(out, monkeypatch):
    side, page = scanned(out, pages(out), monkeypatch)
    page.controller.on_finished(DocumentSessionResult(error=OSError("synthetic full disk")))
    assert side.active
    assert page.controller.banner.kind == "error"


# -- the pages stay on the screen ---------------------------------------------------------------


def test_the_pages_stay_while_saving_and_go_with_the_next_scan(out, monkeypatch):
    side, page = scanned(out, pages(out, 3), monkeypatch)
    assert side.shown
    side.save()
    assert side.shown
    page.controller.on_finished(clean_document(out))
    assert side.shown
    page.controller.start_scan()
    assert not side.shown


def test_saved_pages_are_edited_again_at_once_without_reading_the_scan_again(out, monkeypatch):
    side, page = scanned(out, pages(out), monkeypatch)
    page.controller.on_finished(clean_document(out))
    page.worker.analyse_folder = lambda *args: pytest.fail("the pages were read again")
    side.reopen()
    assert side.active and page.controller.banner is None
    side.edit("rotate", 1, 1)
    side.save()
    assert page.worker.names[-1] == "write"


# -- a page preview does not hold the user up -----------------------------------------------------


@pytest.mark.parametrize("action", ["save", "back"])
def test_save_and_back_wait_for_the_running_preview_by_themselves(out, monkeypatch, action):
    side, page = scanned(out, pages(out, 3), monkeypatch)
    side.preview(3)
    page.worker.busy = True
    assert side.can_save
    getattr(side, action)()
    assert page.controller.state is State.REVIEWING
    assert not side.can_save, "it was asked for once already"
    page.worker.busy = False
    side.preview_ready((side.state.draft, 3, None, ""))
    if action == "save":
        assert page.worker.names[-1] == "write"
    else:
        assert page.controller.state is State.CHECKING


def saved_page_loading(out, monkeypatch):
    """A saved scan, one page of which is just being loaded for the large view."""
    side, page = scanned(out, pages(out), monkeypatch)
    page.controller.on_finished(clean_document(out))
    side.preview(3)
    page.worker.busy = True
    return side, page


def test_scan_next_waits_for_the_page_being_loaded_by_itself(out, monkeypatch):
    side, page = saved_page_loading(out, monkeypatch)
    assert page.controller.can_scan
    page.controller.start_scan()
    page.controller.start_scan()  # an impatient second press asks for nothing more
    assert page.controller.state is State.DONE
    page.worker.busy = False
    side.preview_ready((side.state.draft, 3, None, ""))
    assert page.controller.state is State.SCANNING


def test_a_page_loaded_without_a_press_starts_no_scan(out, monkeypatch):
    side, page = saved_page_loading(out, monkeypatch)
    page.worker.busy = False
    side.preview_ready((side.state.draft, 3, None, ""))
    assert page.controller.state is State.DONE


def test_save_is_still_refused_while_another_job_runs(out, monkeypatch):
    side, page = scanned(out, pages(out, 3), monkeypatch)
    page.worker.busy = True
    assert not side.can_save
    with pytest.raises(ActionBlockedError):
        side.save()


def test_looking_at_pages_does_not_count_as_an_edit(out, monkeypatch):
    side, _page = scanned(out, pages(out, 1, 3), monkeypatch)
    assert side.flush()
    side.edit("keep", 1)
    assert side.state.focus == 3 and not side.dirty
    side.edit("remove", 3)
    assert side.dirty
