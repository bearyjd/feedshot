"""Leave out a back that holds nothing but what other sheets put there.

The flags of ``neighbours`` are hints from a coarse map; a short note over dense print has them too,
so they never drop a page. Here the pixels are read again and every mark must be explained:

* **Ink rubbed off the facing print** (``is_set_off``). Paper that was stored in a stack takes toner
  from the sheet it lies against: a mirrored, broken copy, a little off. The ink of the back, down
  to ``FAINT_CONTRAST`` levels under the paper, is laid on the mirrored print of the facing front at
  one offset of at most ``REACH_MM`` each way, the one that covers most of it. The page is blank
  when all of this holds there: the print covers ``FAINT_SHARE`` of all that ink and ``MARKS_SHARE``
  of the marks' ink; it covers ``MARK_SHARE`` of every single mark (within ``SLACK_PX`` more: paper
  is not flat); and the ink is in ``PIECES_MIN`` pieces or more, spread over ``SPREAD_MM`` of the
  page's height. The spread is what keeps a note: a word or a number that happens to lie on print
  stands in one place, and a longer text does not lie on other print letter by letter.
* **A hole of the stack** (``_holes``). A staple goes through every sheet. A mark that is a
  hole by size, shape, grey and place, but that the sheet's own front does not show where it should
  (the feeder moved it), is a hole when the back of a neighbouring sheet has one of the same size
  and grey within ``STACK_SHIFT_MM`` of the same spot, and that one is a hole its own front shows.
  So are two or more that the sheet's own front does show, all off by one shift of at most
  ``PAIR_SHIFT_MM``: more than a lone hole may be off, but marks that only look alike do not share
  a shift.

One mark that is neither keeps the page, and so does anything that cannot be compared. Only backs
are judged, and only against the sheets next to them in the order of the scan. A page left out can
be brought back in the review, as any blank page can.

Limits: the lines of ruled paper or of an empty form, printed alike on both sides, explain each
other, so an empty ruled back is left out, but not one with anything written on it; a single dot or
short dash that lies on print, on a back that has rubbed-off ink all over, is taken for that ink.
"""

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

import cv2
import numpy as np

from fastfoto_linux.documents.draft import Flag, PageAnalysis
from fastfoto_linux.documents.holes import (
    Hole,
    counterpart_exists,
    hole_shape,
    same_spot,
    share_one_shift,
)
from fastfoto_linux.documents.loader import WHITE
from fastfoto_linux.documents.marks import (
    BACKGROUND_KERNEL_MM,
    BLANK_MARGIN_MM,
    WORK_DPI,
    Mark,
    find_marks,
    shrink_keeping_darkest,
)
from fastfoto_linux.documents.trim import Trimmed
from fastfoto_linux.documents.units import MM_PER_INCH, mm_to_px
from fastfoto_linux.imaging import darkest_channel

FAINT_CONTRAST = 20  # levels darker than the paper around it: ink that counts as evidence
MARK_CONTRAST = 45  # ... and the ink of a mark (``marks.LOCAL_CONTRAST``)
PRINT_TONE = 150  # a pixel of the facing front darker than this is print
REACH_MM = 2.5  # the copy lies at most this far off, each way (real: 2.3 at most)
SLACK_PX = 1  # working pixels: how far a single mark may lie off the page's offset
FAINT_SHARE = 0.85  # of all the ink lies on the print (real: 0.88 or more; elsewhere: 0.86 at most)
MARKS_SHARE = 0.95  # of the ink of the marks
MARK_SHARE = 0.85  # of the ink of every mark (real: 0.86 or more)
PIECES_MIN = 5  # pieces of ink ...
SPREAD_MM = 50.0  # ... over this much of the page's height
PIECE_MIN_MM = 0.6  # a smaller piece is dust or grain
PIECES_MAX = 3000  # more than this is a printed page (or a dirty one): kept
MARKS_MAX = 250  # the same for marks
STACK_SHIFT_MM = 2.0  # a hole of the stack lies this near on the next sheet's back
PAIR_SHIFT_MM = 4.0  # two holes or more may be off this far, together (real: 3.6)
SIDES = 2

logger = logging.getLogger(__name__)

Load = Callable[[int], Trimmed]


@dataclass(frozen=True)
class _Piece:
    """The pixels of one piece of ink, its top left corner in the frame (working pixels)."""

    y: int
    x: int
    ink: np.ndarray


def _framed(side: Trimmed, factor: int) -> np.ndarray:
    """The darkest channel of a page in working pixels, laid in the scanner's frame (white
    round it), so that the two sides can be mirrored and compared."""
    grey = shrink_keeping_darkest(darkest_channel(side.page.pixels), factor)
    height, width = side.page.pixels.shape[:2]
    frame = np.full(
        ((height + side.top) // factor + 1, (width + side.left + side.right) // factor),
        WHITE,
        dtype=np.uint8,
    )
    top, left = side.top // factor, side.left // factor
    part = frame[top : top + grey.shape[0], left : left + grey.shape[1]]
    part[:] = grey[: part.shape[0], : part.shape[1]]
    return frame


def _depth(frame: np.ndarray, work_dpi: float) -> np.ndarray:
    """How many levels every pixel is darker than the paper around it."""
    size = mm_to_px(BACKGROUND_KERNEL_MM, work_dpi) | 1
    paper = cv2.morphologyEx(frame, cv2.MORPH_CLOSE, np.ones((size, size), np.uint8))
    return cv2.subtract(paper, frame)


def _ink_of_marks(
    marks: Sequence[Mark], side: Trimmed, depth: np.ndarray, factor: int
) -> list[_Piece]:
    pieces = []
    for mark in marks:
        y0, x0 = (mark.y0 + side.top) // factor, (mark.x0 + side.left) // factor
        y1, x1 = (mark.y1 + side.top) // factor + 1, (mark.x1 + side.left) // factor + 1
        pieces.append(_Piece(y0, x0, depth[y0:y1, x0:x1] >= MARK_CONTRAST))
    return pieces


def _faint_pieces(
    side: Trimmed, depth: np.ndarray, holes: Sequence[Mark], factor: int
) -> list[_Piece]:
    """All the ink inside the blank margin, faint ink too, in pieces. The ``holes`` are left out,
    and so is a speck that looks like one: it is no evidence for or against ink from another sheet
    (a mark that looks like one must still be explained, see ``is_set_off``)."""
    work_dpi = side.page.dpi / factor
    margin = mm_to_px(BLANK_MARGIN_MM, work_dpi)
    ink = np.zeros(depth.shape, dtype=np.uint8)
    top, left = side.top // factor + margin, side.left // factor + margin
    bottom = (side.top + side.page.pixels.shape[0]) // factor - margin
    right = (side.left + side.page.pixels.shape[1]) // factor - margin
    ink[top:bottom, left:right] = depth[top:bottom, left:right] >= FAINT_CONTRAST
    for hole in holes:
        rows = slice((hole.y0 + side.top) // factor - 2, (hole.y1 + side.top) // factor + 3)
        columns = slice((hole.x0 + side.left) // factor - 2, (hole.x1 + side.left) // factor + 3)
        ink[rows, columns] = 0
    count, labels, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    least = max(2, mm_to_px(PIECE_MIN_MM, work_dpi))
    pieces = []
    for label in range(1, count):
        x, y, width, height, area = stats[label].tolist()
        if max(width, height) < least or area < 2 * least:
            continue
        box = Mark(
            max(0, x * factor - side.left),
            max(0, y * factor - side.top),
            (x + width) * factor - side.left,
            (y + height) * factor - side.top,
        )
        if hole_shape(side.page, box) is None:
            pieces.append(_Piece(y, x, labels[y : y + height, x : x + width] == label))
            if len(pieces) > PIECES_MAX:
                break
    return pieces


def _covered(pieces: Sequence[_Piece], print_: np.ndarray, reach: int) -> np.ndarray:
    """For every piece the share of its pixels on ``print_`` at every offset of up to ``reach``
    pixels: shape (pieces, 2 reach + 1, 2 reach + 1). Off the frame there is no print."""
    height, width = print_.shape
    bottom = max(piece.y + piece.ink.shape[0] for piece in pieces) - height
    right = max(piece.x + piece.ink.shape[1] for piece in pieces) - width
    canvas = cv2.copyMakeBorder(
        print_.astype(np.float32),
        reach,
        reach + max(0, bottom),
        reach,
        reach + max(0, right),
        cv2.BORDER_CONSTANT,
        value=0,
    )
    shares = []
    for piece in pieces:
        rows, columns = piece.ink.shape
        area = canvas[piece.y : piece.y + rows + 2 * reach, piece.x : piece.x + columns + 2 * reach]
        hits = cv2.matchTemplate(area, piece.ink.astype(np.float32), cv2.TM_CCORR)
        shares.append(hits / max(1, int(piece.ink.sum())))
    return np.stack(shares)


def _with_slack(shares: np.ndarray) -> np.ndarray:
    """``shares`` with every piece free to lie ``SLACK_PX`` off the common offset: paper is not
    flat, and two sheets are not fed at quite the same speed."""
    near = np.ones((2 * SLACK_PX + 1, 2 * SLACK_PX + 1), np.uint8)
    return np.stack([cv2.dilate(share, near) for share in shares])


def _weighted(shares: np.ndarray, pieces: Sequence[_Piece]) -> np.ndarray:
    """The share of all the pixels of ``pieces`` that is covered, at every offset."""
    sizes = np.array([piece.ink.sum() for piece in pieces], dtype=np.float64)
    return np.tensordot(sizes, shares, axes=1) / max(1.0, float(sizes.sum()))


def _spread_enough(pieces: Sequence[_Piece], work_dpi: float) -> bool:
    if not PIECES_MIN <= len(pieces) <= PIECES_MAX:
        return False
    rows = [piece.y for piece in pieces]
    return (max(rows) - min(rows)) * MM_PER_INCH / work_dpi >= SPREAD_MM


def is_set_off(
    marks: Sequence[Mark], back: Trimmed, front: Trimmed, holes: Sequence[Mark] = ()
) -> bool:
    """Whether all the ink of ``back`` came off the print of ``front``, the side of another
    sheet that lay against it (see the module's text). ``marks`` are the marks to explain, and
    ``holes`` those that are explained already."""
    dpi = back.page.dpi
    if not marks or len(marks) > MARKS_MAX or front.page.dpi != dpi:
        return False
    factor = max(1, int(dpi // WORK_DPI))
    work_dpi = dpi / factor
    own, other = _framed(back, factor), _framed(front, factor)
    if abs(own.shape[1] - other.shape[1]) > mm_to_px(REACH_MM, work_dpi):
        return False
    depth = _depth(own, work_dpi)
    pieces = _faint_pieces(back, depth, holes, factor)
    if not _spread_enough(pieces, work_dpi):
        return False
    printed = (other[:, ::-1] < PRINT_TONE).astype(np.uint8)
    grown = cv2.dilate(printed, np.ones((3, 3), np.uint8))
    reach = mm_to_px(REACH_MM, work_dpi)
    all_ink = _weighted(_covered(pieces, grown, reach), pieces)
    row, column = np.unravel_index(int(all_ink.argmax()), all_ink.shape)
    if all_ink[row, column] < FAINT_SHARE:
        return False
    inked = _ink_of_marks(marks, back, depth, factor)
    shares = _with_slack(_covered(inked, grown, reach))
    if any(not piece.ink.any() for piece in inked):  # a big flat area: not told from content
        return False
    here = shares[:, row, column]
    whole = _weighted(shares, inked)[row, column]
    return bool(whole >= MARKS_SHARE and here.min() >= MARK_SHARE)


def _own_holes(side: Trimmed, front: Trimmed, margin_mm: float) -> tuple[list[Mark], list[Hole]]:
    """The marks of ``side`` that are holes its own ``front`` shows too, one by one or all off by
    one shift, and their shapes."""
    shapes = [(mark, hole_shape(side.page, mark)) for mark in _marks(side, margin_mm)]
    candidates = [(mark, shape) for mark, shape in shapes if shape is not None]
    if not candidates:
        return [], []
    seen = [hole_shape(front.page, mark) for mark in _marks(front, 0.0)]
    on_front = [shape for shape in seen if shape is not None]
    if not share_one_shift([s for _, s in candidates], side, on_front, front, PAIR_SHIFT_MM):
        candidates = [(m, s) for m, s in candidates if counterpart_exists(s, side, front)]
    return [mark for mark, _ in candidates], [shape for _, shape in candidates]


def _marks(side: Trimmed, margin_mm: float = BLANK_MARGIN_MM) -> tuple[Mark, ...]:
    """The marks that keep a page (the search of ``assess.blank_verdict``)."""
    return find_marks(
        side.page,
        margin_mm=margin_mm,
        trimmed_bottom=side.tail_rows,
        ignore_faint_lines=True,
    )


def _holes(marks: Sequence[Mark], back: Trimmed, number: int, count: int, load: Load) -> list[Mark]:
    """The ``marks`` of the back ``number`` that are holes through its sheet or the stack."""
    shapes = [(mark, hole_shape(back.page, mark)) for mark in marks]
    candidates = [(mark, shape) for mark, shape in shapes if shape is not None]
    if not candidates:
        return []
    holes, _ = _own_holes(back, load(number - 1), BLANK_MARGIN_MM)
    for beside in (number + SIDES, number - SIDES):
        if len(holes) == len(candidates) or not SIDES <= beside <= count:
            continue
        other = load(beside)
        if other.page.dpi != back.page.dpi:
            continue
        _, through = _own_holes(other, load(beside - 1), 0.0)
        holes += [
            mark
            for mark, shape in candidates
            if mark not in holes
            and any(same_spot(shape, back, hole, other, STACK_SHIFT_MM) for hole in through)
        ]
    return holes


def _why_blank(page: PageAnalysis, count: int, load: Load) -> Flag | None:
    """What explains every mark of the back ``page``, or None when something does not."""
    back = load(page.number)
    marks = _marks(back)
    if not marks or len(marks) > MARKS_MAX:
        return None
    holes = _holes(marks, back, page.number, count, load)
    rest = [mark for mark in marks if mark not in holes]
    if not rest:
        return Flag.HOLES_MATCHED
    fronts = [n for n in (page.number + 1, page.number - SIDES - 1) if 1 <= n <= count]
    if any(is_set_off(rest, back, load(n), holes) for n in fronts):
        return Flag.SET_OFF
    return None


def _worth_a_look(page: PageAnalysis, boxes_kept: int) -> bool:
    """A kept back that could be explained: it has few marks, or a flag says where they are from.
    A printed back has more marks than an analysis keeps boxes for, and no such flag."""
    if page.blank or not page.marks or page.partner is None or page.partner > page.number:
        return False
    hinted = bool(page.flags & {Flag.SET_OFF, Flag.HOLE_LIKE})
    return hinted or len(page.marks) < boxes_kept


def without_ghosts(
    pages: Sequence[PageAnalysis],
    load: Load,
    boxes_kept: int,
    before_page: Callable[[int], None] | None = None,
) -> list[PageAnalysis]:
    """``pages`` with the backs that hold only ink or holes of other sheets made blank. ``load``
    reads and trims a page by its raw number; at most the pages of three sheets are held at a time.
    ``before_page`` is called before each page that is looked at (to honour a cancel)."""
    held: dict[int, Trimmed] = {}

    def cached(number: int) -> Trimmed:
        if number not in held:
            held[number] = load(number)
        return held[number]

    settled = []
    for page in pages:
        if not _worth_a_look(page, boxes_kept):
            settled.append(page)
            continue
        if before_page is not None:
            before_page(page.number)
        for number in [n for n in held if n < page.number - SIDES - 1]:
            del held[number]
        why = _why_blank(page, len(pages), cached)
        if why is None:
            settled.append(page)
            continue
        logger.info("page %d (%s) is blank and left out: %s", page.number, page.name, why)
        settled.append(replace(page, blank=True, flags=frozenset({why}), marks=(), encoded=None))
    return settled
