"""Image-array validation and channel arithmetic shared by the packages."""

import cv2
import numpy as np

RGB_NDIM = 3
RGB_CHANNELS = 3
_SPLIT_DTYPES = (np.uint8, np.float32)  # what ``darkest_channel`` gives to ``cv2``


def ensure_rgb_uint8(img: np.ndarray) -> None:
    """Raise ``TypeError`` unless ``img`` is an array, ``ValueError`` unless H x W x 3 uint8."""
    if not isinstance(img, np.ndarray):
        raise TypeError(f"expected a numpy array, got {type(img).__name__}")
    if (
        img.ndim != RGB_NDIM
        or img.shape[2] != RGB_CHANNELS
        or img.dtype != np.uint8
        or img.size == 0
    ):
        raise ValueError(
            f"expected a non-empty RGB uint8 image (H x W x 3), got shape {img.shape} "
            f"dtype {img.dtype}"
        )


def darkest_channel(pixels: np.ndarray) -> np.ndarray:
    """The darkest of the colour channels, so coloured ink and highlighter count as ink; a grey
    page is returned as it is. (``cv2`` takes the minimum of the split channels, 20 times faster
    than ``min(axis=2)`` and the same result. It splits an empty array into nothing.)"""
    if pixels.ndim != RGB_NDIM:
        return pixels
    if pixels.size == 0 or pixels.dtype not in _SPLIT_DTYPES:
        return pixels.min(axis=2)
    red, green, blue = cv2.split(pixels)
    return cv2.min(cv2.min(red, green), blue)


def channel_extremes(pixels: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The darkest and the brightest channel of every pixel of an ``HxWx3`` uint8 array."""
    if pixels.size == 0:  # ``cv2`` splits an empty array into nothing
        return pixels.min(axis=2), pixels.max(axis=2)
    red, green, blue = cv2.split(pixels)
    return cv2.min(cv2.min(red, green), blue), cv2.max(cv2.max(red, green), blue)


def channel_spread(pixels: np.ndarray) -> np.ndarray:
    """The brightest less the darkest channel of every pixel (uint8), a measure of its colour."""
    darkest, brightest = channel_extremes(pixels)
    return brightest - darkest
