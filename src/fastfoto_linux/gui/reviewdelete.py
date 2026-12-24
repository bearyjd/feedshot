"""Delete only unchanged originals from the last successful save, after explicit confirmation."""

import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path

from fastfoto_linux.documents.draft import DocumentDraft
from fastfoto_linux.documents.draft_store import REVIEW_FILE, THUMBS_DIR
from fastfoto_linux.gui.reviewnames import (
    PREVIEW_DIR,
    is_output_preview_name,
    is_source_preview_name,
    output_preview_names,
)

Stamp = tuple[int, int, int, int]
# Finds the page a preview may belong to; whether the whole name is accepted is decided after.
# At most 9 digits: int() refuses absurdly long ones, and no page number is near that.
_PAGE_NAME = re.compile(r"page-([0-9]{4,9})(?![0-9])")


def _stamp(info: os.stat_result) -> Stamp:
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("an original page is no longer a regular file")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


@dataclass(frozen=True)
class SavedOriginals:
    folder: Path
    identity: tuple[int, int]
    originals: tuple[tuple[str, Stamp], ...]
    artifacts: tuple[tuple[str, Stamp], ...]


def capture_originals(draft: DocumentDraft) -> SavedOriginals:
    if draft.raw_dir is None or draft.raw_dir.is_symlink():
        raise ValueError("the original folder cannot be a symbolic link")
    folder = draft.raw_dir.resolve(strict=True)
    info = folder.stat()
    originals = []
    for page in draft.pages:
        if Path(page.name).name != page.name:
            raise ValueError("an original page has an unsafe name")
        stamp = _stamp((folder / page.name).lstat())
        if stamp[2:] != (page.size, page.mtime_ns):
            raise ValueError("the original pages changed since they were analysed")
        originals.append((page.name, stamp))
    names = [REVIEW_FILE]
    if not (folder / THUMBS_DIR).is_symlink():
        names.extend(f"{THUMBS_DIR}/page-{page.number:04d}.jpg" for page in draft.pages)
    names.extend(_preview_names(folder, frozenset(page.number for page in draft.pages)))
    artifacts = []
    for name in names:
        try:
            artifacts.append((name, _stamp((folder / name).lstat())))
        except (OSError, ValueError):
            continue
    return SavedOriginals(folder, (info.st_dev, info.st_ino), tuple(originals), tuple(artifacts))


def _preview_names(folder: Path, numbers: frozenset[int]) -> list[str]:
    """The generated previews of pages ``numbers``, accepted by their strict names only.

    One listing of the previews folder, which must not be a link: this runs on the UI thread, and
    looking for every possible name of every page took seconds for a long document.
    """
    root = folder / PREVIEW_DIR
    if root.is_symlink():
        return []
    try:
        with os.scandir(root) as entries:
            listed = [entry.name for entry in entries]
    except OSError:
        return []
    fixed: dict[int, frozenset[str]] = {}  # the names a page can have that hold no hash or angle
    found = []
    for name in listed:
        match = _PAGE_NAME.match(name)
        number = int(match[1]) if match else 0
        if number not in numbers:
            continue
        if number not in fixed:
            fixed[number] = frozenset((f"page-{number:04d}.jpg", *output_preview_names(number)))
        if (
            name in fixed[number]
            or is_source_preview_name(number, name)
            or is_output_preview_name(number, name)
        ):
            found.append(f"{PREVIEW_DIR}/{name}")
    return found


def delete_originals(saved: SavedOriginals) -> None:
    """No recursive removal and no traversal through links; unknown or newer files stay."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    descriptor = os.open(saved.folder, flags)
    try:
        info = os.fstat(descriptor)
        if (info.st_dev, info.st_ino) != saved.identity:
            raise ValueError("the original folder was replaced; nothing was deleted")
        for name, stamp in saved.originals:
            current = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
            if _stamp(current) != stamp:
                raise ValueError("the original pages changed; nothing was deleted")
        for name, _stamp_value in saved.originals:
            os.unlink(name, dir_fd=descriptor)
        for name, stamp in saved.artifacts:
            _delete_artifact(descriptor, name, stamp, flags)
    finally:
        os.close(descriptor)


def _delete_artifact(root: int, name: str, stamp: Stamp, flags: int) -> None:
    path = Path(name)
    descriptor = root
    try:
        if path.parent != Path("."):
            descriptor = os.open(str(path.parent), flags, dir_fd=root)
        info = os.stat(path.name, dir_fd=descriptor, follow_symlinks=False)
        if _stamp(info) == stamp:
            os.unlink(path.name, dir_fd=descriptor)
    except (OSError, ValueError):
        pass  # a missing or newer generated file stays; no unrelated file is touched
    finally:
        if descriptor != root:
            os.close(descriptor)
