"""The saturating uint8 arithmetic in the restore stage equals the plain signed formula."""

import cv2
import numpy as np
import pytest

from fastfoto_linux.enhance import restore

SHAPES = ((1, 1), (1, 5), (5, 1), (41, 67))
VIEWS = {
    "whole": np.s_[:, :],
    "crop": np.s_[1:, 2:],
    "strided": np.s_[::2, ::3],
    "mirrored": np.s_[:, ::-1],
}
MOVES = ((1.0, 0.0), (2.0, -40.0), (0.3, 90.0), (0.0, 0.0), (0.0, 255.0), (1e6, -1e7))


def _noise(shape: tuple[int, int], low: int = 0, high: int = 256) -> np.ndarray:
    return np.random.default_rng(7).integers(low, high, (*shape, 3), dtype=np.uint8)


def _views(low: int = 0, high: int = 256) -> list[np.ndarray]:
    cut = [_noise(shape, low, high)[view] for shape in SHAPES for view in VIEWS.values()]
    return [view for view in cut if view.size]


@pytest.mark.parametrize("band", [1, 66, 200, restore.HIST_BAND_PIXELS])
def test_histograms_count_every_pixel(band: int, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(restore, "HIST_BAND_PIXELS", band)
    for img in _views():
        expected = [np.bincount(img[..., c].ravel(), minlength=256) for c in range(3)]
        actual = restore._histograms(img)
        assert actual.dtype == np.int64
        assert np.array_equal(actual, expected)


@pytest.mark.parametrize("gain,offset", MOVES)
def test_luminance_move_adds_one_signed_delta_to_every_channel(gain: float, offset: float) -> None:
    for img in _views():
        before = img.copy()
        luma = restore._luma(img)
        moved = np.clip(np.rint(gain * np.arange(256, dtype=np.float32) + offset), 0, 255)
        delta = moved[luma].astype(int) - luma
        expected = np.clip(img.astype(int) + delta[..., None], 0, 255)
        assert np.array_equal(restore._luminance_move(img, luma, gain, offset), expected)
        assert np.array_equal(img, before)


@pytest.mark.parametrize("gain", [1.0001, 1.15, restore.MAX_SATURATION_GAIN])
def test_saturation_applies_only_the_change_of_the_boost(
    gain: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(restore, "mean_chroma", lambda _ab: 0.0)  # deficit 1: the full gain
    changed = False
    for img in _views():
        before = img.copy()
        lab = cv2.cvtColor(img, cv2.COLOR_RGB2LAB)
        boosted = lab.copy()
        chroma = lab[..., 1:].astype(np.float32) - 128.0
        scale = 1.0 + (gain - 1.0)
        boosted[..., 1:] = np.clip(np.rint(chroma * scale + 128.0), 0, 255).astype(np.uint8)
        change = cv2.cvtColor(boosted, cv2.COLOR_LAB2RGB).astype(int)
        change -= cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)
        actual = restore._recover_saturation(img, gain, (0, img.shape[0], 0, img.shape[1]))
        assert np.array_equal(actual, np.clip(img.astype(int) + change, 0, 255))
        assert np.array_equal(img, before)
        changed = changed or not np.array_equal(actual, img)
    assert changed == (gain > 1.1)  # the tiny gain rounds away, the others must act
