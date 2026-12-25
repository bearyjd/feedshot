"""A back that holds nothing but ink rubbed off the facing sheet is blank; a note never is.

Toner of a stack that was stored rubs off on the back it lies against: a mirrored, broken copy of
the facing print, over the whole page. Such a back is left out. One mark that the facing print does
not explain, or too little ink spread too narrowly to be sure, keeps the page. Numbers only: nothing
here is a real pixel.
"""

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytest

from fastfoto_linux.documents import DocumentSettings, OcrMode
from fastfoto_linux.documents.analyse import analyse_document
from fastfoto_linux.documents.draft import DocumentDraft, Flag
from tests.doc_synth import Scene, px
from tests.doc_synth_holes import HOLE_TONE, Hole, Painter, dash, holes_painter, sheet
from tests.documents.helpers import write_scene
from tests.documents.holes_helpers import mirrored

DPIS = [200, 300]
WORDS = ("the quick brown", "fox had jumped", "over a lazy dog", "and then slept", "until morning")
RUBBED = 0.45  # the share of the print's blobs that came off on the back
SHIFT_MM = (1.2, -0.8)


def text(x_mm: float, y_mm: float, words: str, tone: int = 0, scale: float = 0.55) -> Painter:
    def paint(scene: Scene) -> Scene:
        image = scene.image.copy()
        at = (scene.paper_x[0] + px(x_mm, scene.dpi), scene.paper_top + px(y_mm, scene.dpi))
        size = scale * scene.dpi / 100
        width = max(1, round(scene.dpi / 100))
        cv2.putText(image, words, at, cv2.FONT_HERSHEY_SIMPLEX, size, (tone,) * 3, width)
        return replace(scene, image=image)

    return paint


def printed(salt: int = 0) -> list[Painter]:
    return [text(12.0, 18.0 + 10.0 * row, WORDS[(row + salt) % len(WORDS)]) for row in range(10)]


def rubbed_off(painters: Sequence[Painter], seed: int = 0, tone: int = 40) -> Painter:
    """Part of the ink of ``painters``, mirrored and a little off, as it comes off on a back."""

    def paint(scene: Scene) -> Scene:
        source = replace(scene, image=np.full_like(scene.image, 255))
        for painter in painters:
            source = painter(source)
        ink = (source.image.min(axis=2) < 100)[:, ::-1]
        ink = np.roll(ink, (px(SHIFT_MM[1], scene.dpi), px(SHIFT_MM[0], scene.dpi)), axis=(0, 1))
        cells = np.random.default_rng(seed).random((60, 60)) < RUBBED
        size = (ink.shape[1], ink.shape[0])
        came = cv2.resize(cells.astype(np.uint8), size, interpolation=cv2.INTER_NEAREST) > 0
        image = scene.image.copy()
        image[ink & came] = tone
        return replace(scene, image=image)

    return paint


def analysed(
    tmp_path: Path, dpi: int, sheets: Sequence[tuple[Sequence, Sequence]], **changes: Any
) -> DocumentDraft:
    raw = tmp_path / "raw"
    raw.mkdir()
    paths = []
    for index, (front, back) in enumerate(sheets):
        for side, scene in enumerate(sheet(dpi, front, back, seed=index)):
            paths.append(write_scene(raw / f"page-{2 * index + side + 1:02d}.png", scene))
    settings = replace(
        DocumentSettings(output_root=tmp_path, ocr=OcrMode.OFF, duplex=True), **changes
    )
    return analyse_document(paths, settings, encode=True)


@pytest.mark.parametrize("dpi", DPIS)
def test_a_back_with_only_ink_of_the_next_sheets_print_is_blank(tmp_path: Path, dpi: int) -> None:
    nxt = printed(2)
    draft = analysed(tmp_path, dpi, [(printed(), [rubbed_off(nxt)]), (nxt, [])])
    back = draft.pages[1]
    assert back.blank
    assert back.flags == {Flag.SET_OFF}
    assert back.marks == ()
    assert back.encoded is None
    assert draft.dropped == (2, 4)


@pytest.mark.parametrize("dpi", DPIS)
def test_a_back_with_only_ink_of_the_previous_sheets_print_is_blank(
    tmp_path: Path, dpi: int
) -> None:
    first = printed(3)
    draft = analysed(tmp_path, dpi, [(first, []), (printed(), [rubbed_off(first)])])
    assert draft.pages[3].blank


@pytest.mark.parametrize("note", ["7", "ok", "over", "paid 1997", "see Boris"])
@pytest.mark.parametrize("dpi", DPIS)
def test_a_note_beside_the_rubbed_off_ink_keeps_the_page(
    tmp_path: Path, dpi: int, note: str
) -> None:
    nxt = printed(2)
    back = [rubbed_off(nxt), text(30.0, 113.0, note, scale=0.7)]
    draft = analysed(tmp_path, dpi, [(printed(), back), (nxt, [])])
    assert not draft.pages[1].blank


@pytest.mark.parametrize("note", ["7", "-", "ok", "over", "paid 1997"])
@pytest.mark.parametrize("dpi", DPIS)
def test_a_note_alone_over_dense_print_keeps_the_page(tmp_path: Path, dpi: int, note: str) -> None:
    nxt = printed(2)
    draft = analysed(tmp_path, dpi, [(printed(), [text(30.0, 52.0, note, scale=0.7)]), (nxt, [])])
    assert not draft.pages[1].blank


@pytest.mark.parametrize("dpi", DPIS)
def test_a_printed_back_is_kept(tmp_path: Path, dpi: int) -> None:
    draft = analysed(tmp_path, dpi, [(printed(), printed(1)), (printed(2), printed(3))])
    assert not any(page.blank for page in draft.pages)


@pytest.mark.parametrize("dpi", DPIS)
def test_ink_that_no_neighbour_explains_keeps_the_page(tmp_path: Path, dpi: int) -> None:
    draft = analysed(tmp_path, dpi, [(printed(), [rubbed_off(printed(4))]), (printed(2), [])])
    assert not draft.pages[1].blank


def test_a_front_is_never_left_out_for_the_print_of_its_neighbour(tmp_path: Path) -> None:
    nxt = printed(2)
    draft = analysed(tmp_path, 200, [([rubbed_off(nxt)], []), (nxt, [])])
    assert not draft.pages[0].blank


def test_keep_blank_keeps_it(tmp_path: Path) -> None:
    nxt = printed(2)
    draft = analysed(tmp_path, 200, [(printed(), [rubbed_off(nxt)]), (nxt, [])], keep_blank=True)
    assert not draft.pages[1].blank


# ---- a staple hole that the front does not show where it should ---------------------------------

HOLE = (dash(12.0, 7.0, 1.4, 1.1),)
OFF = (dash(16.5, 7.0, 1.4, 1.1),)  # the front shows it too far off to match


@pytest.mark.parametrize("dpi", DPIS)
def test_a_hole_that_the_next_sheet_has_at_the_same_spot_is_a_hole(
    tmp_path: Path, dpi: int
) -> None:
    odd = ([*printed(), holes_painter(mirrored(OFF))], [holes_painter(HOLE)])
    good = ([*printed(1), holes_painter(mirrored(HOLE))], [holes_painter(HOLE)])
    draft = analysed(tmp_path, dpi, [odd, good])
    assert draft.pages[1].blank
    assert draft.pages[1].flags == {Flag.HOLES_MATCHED}


@pytest.mark.parametrize("dpi", DPIS)
def test_a_hole_no_other_sheet_has_keeps_the_page(tmp_path: Path, dpi: int) -> None:
    odd = ([*printed(), holes_painter(mirrored(OFF))], [holes_painter(HOLE)])
    draft = analysed(tmp_path, dpi, [odd, (printed(1), [])])
    assert not draft.pages[1].blank


@pytest.mark.parametrize("dpi", DPIS)
def test_a_grey_mark_at_the_same_spot_of_two_backs_that_is_no_hole_keeps_both(
    tmp_path: Path, dpi: int
) -> None:
    """The neighbour's mark must itself be a hole its own front shows."""
    side = (printed(), [holes_painter(HOLE, HOLE_TONE)])
    draft = analysed(tmp_path, dpi, [side, side])
    assert not draft.pages[1].blank
    assert not draft.pages[3].blank


# ---- two holes that are off by the same shift ----------------------------------------------------


def _pair(x_mm: float, gap_mm: float) -> list[Hole]:
    return [dash(x_mm, 7.0, 1.4, 1.1), dash(x_mm + gap_mm, 7.0, 1.4, 1.1)]


@pytest.mark.parametrize(
    ("front_gap", "shift", "blank"),
    [(11.0, 3.4, True), (13.0, 2.6, False), (11.0, 5.5, False)],
    ids=["one-shift", "two-shifts", "too-far"],
)
@pytest.mark.parametrize("dpi", DPIS)
def test_two_holes_off_by_one_shift_are_holes(
    tmp_path: Path, dpi: int, front_gap: float, shift: float, blank: bool
) -> None:
    front = [*printed(), holes_painter(mirrored(_pair(12.0 + shift, front_gap)))]
    back = [holes_painter(_pair(12.0, 11.0))]
    draft = analysed(tmp_path, dpi, [(front, back)])
    assert draft.pages[1].blank is blank
