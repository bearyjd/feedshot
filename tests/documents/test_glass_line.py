"""Dirt on the scanner's glass draws a grey line down the page and on past the paper's end.

The line in the backing band is the scanner's: it does not keep the band, the page notes it, and
when several pages of one side have it the user is told to clean the glass. Ink is far darker.
"""

import pytest

from fastfoto_linux.documents.draft import (
    GLASS_LINE,
    DocumentDraft,
    PageAnalysis,
    TrimBox,
    glass_line_pages,
)
from fastfoto_linux.documents.trim import trim_page
from tests.doc_synth_band import with_jpeg
from tests.documents.helpers import colour_page
from tests.documents.test_trim_band_real import assert_band_cut, frame
from tests.documents.test_trim_band_streak import (
    DPIS,
    backing_rows,
    px,
    streak_column,
    streaked,
    strip_top,
)

DIRT_RGB = (180, 187, 194)  # 41 from the backing, darker, its hue
EDGE_RGB = (189, 197, 205)  # 23: only just not backing
BLUE_INK_RGB = (175, 190, 215)


@pytest.mark.parametrize("tilt", [0.0, 1.5])
@pytest.mark.parametrize("dpi", DPIS)
def test_a_grey_line_down_the_whole_band_is_the_scanners(dpi: int, tilt: float) -> None:
    scene = frame(dpi, tilt_deg=tilt)
    scene = with_jpeg(streaked(scene, streak_column(scene), px(0.35, dpi), DIRT_RGB))
    result = trim_page(colour_page(scene))
    assert_band_cut(scene, result)
    assert result.glass_line


@pytest.mark.parametrize("dpi", DPIS)
def test_a_clean_band_has_no_glass_line(dpi: int) -> None:
    result = trim_page(colour_page(frame(dpi)))
    assert result.band_bottom
    assert not result.glass_line


@pytest.mark.parametrize(
    ("width_mm", "share", "rgb"),
    [(1.2, 1.0, DIRT_RGB), (0.4, 0.5, DIRT_RGB), (0.4, 1.0, (100, 100, 100))],
    ids=["too wide", "half the band", "ink"],
)
@pytest.mark.parametrize("dpi", DPIS)
def test_any_other_dark_line_keeps_the_band(
    dpi: int, width_mm: float, share: float, rgb: tuple[int, int, int]
) -> None:
    scene = frame(dpi)
    column = streak_column(scene)
    first, last = strip_top(scene), backing_rows(scene, column)[1]
    rows = (first, first + round(share * (last - first)))
    result = trim_page(
        colour_page(with_jpeg(streaked(scene, column, px(width_mm, dpi), rgb, rows)))
    )
    assert not result.band_bottom
    assert not result.glass_line


@pytest.mark.parametrize("dpi", DPIS)
def test_a_narrow_shade_that_is_barely_darker_than_the_backing_does_not_keep_the_band(
    dpi: int,
) -> None:
    scene = frame(dpi)
    column = streak_column(scene)
    first, last = strip_top(scene), backing_rows(scene, column)[1]
    middle = (first + (last - first) // 4, first + 3 * (last - first) // 4)
    scene = with_jpeg(streaked(scene, column, px(0.5, dpi), EDGE_RGB, middle))
    result = trim_page(colour_page(scene))
    assert_band_cut(scene, result)
    assert not result.glass_line


def _draft(lined: set[int], pages: int = 8) -> DocumentDraft:
    return DocumentDraft(
        pages=tuple(
            PageAnalysis(
                number=number,
                name=f"page-{number}.png",
                size=1,
                mtime_ns=1,
                dpi=300,
                trim=TrimBox(0, 0, 100, 100),
                blank=False,
                partner=number + 1 if number % 2 else number - 1,
                detail=(GLASS_LINE,) if number in lined else (),
            )
            for number in range(1, pages + 1)
        ),
        raw_dir=None,
        duplex=True,
        keep_blank=False,
    )


@pytest.mark.parametrize(
    ("lined", "told"),
    [
        (set(), ()),
        ({1, 3}, ()),
        ({1, 2, 3, 4}, ()),  # two on each side of the paper: not the same glass
        ({1, 3, 7}, (1, 3, 7)),
        ({2, 4, 6, 1}, (2, 4, 6)),
    ],
)
def test_three_pages_of_one_side_say_the_glass_is_dirty(
    lined: set[int], told: tuple[int, ...]
) -> None:
    assert glass_line_pages(_draft(lined)) == told
