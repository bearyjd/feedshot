"""The unedited "before" preview is encoded once per source and never outlives it."""

import gc
import importlib
import weakref
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from threading import Barrier, Event

import numpy as np
import pytest

from fastfoto_linux.photo_edits import (
    PhotoEditCancelledError,
    PhotoEditRecipe,
    PhotoGeometry,
    PhotoPreview,
    PhotoSource,
    PhotoTone,
    make_preview,
    update_geometry,
)
from tests.photo_edits.helpers import source_at

renderer = importlib.import_module("fastfoto_linux.photo_edits.render")
THREADS = 4
STUCK_SECONDS = 20  # only a failing run waits this long
LEVEL = PhotoGeometry()
ANGLED = PhotoGeometry(straighten_tenths=23)


def _preview(
    source: PhotoSource, folder: Path, generation: int, geometry: PhotoGeometry = LEVEL
) -> PhotoPreview:
    toned = PhotoEditRecipe(source, tone=PhotoTone(brightness=generation))
    recipe = update_geometry(toned, geometry)
    return make_preview(
        source, recipe, cache_dir=folder / "cache", generation=generation, cancel=Event()
    )


@pytest.fixture
def source_encodes(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Identity of every source pixel array that is encoded as a whole."""
    seen: list[int] = []
    original = renderer._preview_jpeg

    def record(pixels: np.ndarray, *, bounded: bool, icc_profile: bytes | None) -> tuple:
        if not pixels.flags.writeable:  # only a source is read-only; rendered buffers are owned
            seen.append(id(pixels))
        return original(pixels, bounded=bounded, icc_profile=icc_profile)

    monkeypatch.setattr(renderer, "_preview_jpeg", record)
    return seen


def test_later_previews_reuse_the_encoded_source_in_a_new_file(
    tmp_path: Path, source_encodes: list[int]
) -> None:
    source = source_at(tmp_path)
    previews = [
        _preview(source, tmp_path, generation, geometry)
        for generation, geometry in enumerate((LEVEL, ANGLED, LEVEL, ANGLED), start=1)
    ]
    assert source_encodes == [id(source.pixels)]
    assert len({preview.before for preview in previews}) == len(previews)
    expected, _ = renderer._preview_jpeg(source.pixels, bounded=True, icc_profile=None)
    assert all(preview.before.read_bytes() == expected for preview in previews)


def test_each_source_has_its_own_before_image(tmp_path: Path, source_encodes: list[int]) -> None:
    first = source_at(tmp_path)
    second = replace(first, pixels=255 - first.pixels)  # same path and hash, other pixels
    one, two = _preview(first, tmp_path, 1), _preview(second, tmp_path, 2)
    assert source_encodes == [id(first.pixels), id(second.pixels)]
    assert one.before.read_bytes() != two.before.read_bytes()


def test_the_cache_holds_only_bytes_and_does_not_keep_a_source_alive(tmp_path: Path) -> None:
    source = source_at(tmp_path)
    _preview(source, tmp_path, 1)
    assert type(renderer._BEFORE_JPEGS[source]) is bytes
    held = len(renderer._BEFORE_JPEGS)
    alive = weakref.ref(source)
    del source
    gc.collect()
    assert alive() is None
    assert len(renderer._BEFORE_JPEGS) < held


def test_a_cancelled_or_failed_preview_leaves_the_next_one_correct(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = source_at(tmp_path)
    recipe = PhotoEditRecipe(source)
    original = renderer._preview_jpeg
    cancel = Event()

    def fail(*_args: object, **_kwargs: object) -> tuple:
        raise OSError("encoder failed")

    def cancel_after(*args: object, **kwargs: object) -> tuple:
        cancel.set()
        return original(*args, **kwargs)

    monkeypatch.setattr(renderer, "_preview_jpeg", fail)
    with pytest.raises(OSError, match="encoder failed"):
        make_preview(source, recipe, cache_dir=tmp_path / "cache", generation=1, cancel=Event())
    assert source not in renderer._BEFORE_JPEGS
    monkeypatch.setattr(renderer, "_preview_jpeg", cancel_after)
    with pytest.raises(PhotoEditCancelledError):
        make_preview(source, recipe, cache_dir=tmp_path / "cache", generation=2, cancel=cancel)
    assert not (tmp_path / "cache").exists()
    monkeypatch.setattr(renderer, "_preview_jpeg", original)
    expected, _ = original(source.pixels, bounded=True, icc_profile=None)
    assert _preview(source, tmp_path, 3).before.read_bytes() == expected


def test_jobs_that_miss_together_get_the_same_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = source_at(tmp_path)
    original = renderer._preview_jpeg
    together = Barrier(THREADS, timeout=STUCK_SECONDS)  # a held lock fails here, not hangs

    def meet(*args: object, **kwargs: object) -> tuple:
        together.wait()  # every job is past its lookup, so none may hold the lock here
        return original(*args, **kwargs)

    monkeypatch.setattr(renderer, "_preview_jpeg", meet)
    with ThreadPoolExecutor(THREADS) as pool:
        blobs = list(pool.map(renderer._before_jpeg, [source] * THREADS))
    assert all(blob is blobs[0] for blob in blobs)
    assert blobs[0] == original(source.pixels, bounded=True, icc_profile=None)[0]
