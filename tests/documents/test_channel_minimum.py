"""The fast channel and block minimums give what the plain numpy reductions give."""

import numpy as np
import pytest

from fastfoto_linux.documents.marks import shrink_keeping_darkest
from fastfoto_linux.imaging import darkest_channel

SHAPES = [(1, 1), (1, 9), (9, 1), (37, 53)]
DTYPES = [np.uint8, np.float32, np.int16]


def noise(shape: tuple[int, ...], dtype: type) -> np.ndarray:
    return np.random.default_rng(5).integers(0, 256, shape).astype(dtype)


def views(pixels: np.ndarray) -> list[np.ndarray]:
    return [pixels, pixels[::-1], pixels[:, ::-1], pixels[::2, ::3]]


@pytest.mark.parametrize("shape", [*SHAPES, (0, 7), (7, 0)])
@pytest.mark.parametrize("dtype", DTYPES)
def test_the_darkest_channel_is_the_minimum_of_the_channels(
    shape: tuple[int, int], dtype: type
) -> None:
    for view in views(noise((*shape, 3), dtype)):
        darkest = darkest_channel(view)
        assert darkest.dtype == dtype
        assert np.array_equal(darkest, view.min(axis=2))


def test_a_grey_page_is_returned_as_it_is() -> None:
    grey = noise((5, 4), np.uint8)
    assert darkest_channel(grey) is grey


@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize("factor", [2, 3, 4])
def test_a_shrunk_page_keeps_the_darkest_pixel_of_each_whole_block(
    shape: tuple[int, int], factor: int
) -> None:
    for view in views(noise(shape, np.uint8)):
        before = view.copy()
        rows, cols = (size // factor for size in view.shape)
        blocks = view[: rows * factor, : cols * factor].reshape(rows, factor, cols, factor)
        assert np.array_equal(shrink_keeping_darkest(view, factor), blocks.min(axis=(1, 3)))
        assert np.array_equal(view, before)


def test_a_factor_of_one_returns_the_page() -> None:
    grey = noise((5, 4), np.uint8)
    assert shrink_keeping_darkest(grey, 1) is grey
