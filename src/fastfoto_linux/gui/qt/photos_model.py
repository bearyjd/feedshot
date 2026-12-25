"""The results grid's model: one row per written photo, with the file URLs QML shows.

A sheet saved whole (not processed) is a row too, flagged ``unprocessed`` with its ``reason``.
"""

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QUrl, Slot

from fastfoto_linux.gui.photoeditside import eligibility
from fastfoto_linux.gui.photos import PhotoItem
from fastfoto_linux.gui.qt.list_model import ItemListModel


def file_url(path: Path | None) -> str:
    """The percent-encoded ``file:`` URL of a path, empty for none or for a relative one."""
    if path is None or not path.is_absolute():
        return ""
    return bytes(QUrl.fromLocalFile(str(path)).toEncoded()).decode()


_FIELDS: dict[str, Callable[[PhotoItem], object]] = {
    "title": lambda item: item.title,
    "album": lambda item: item.album,
    "number": lambda item: item.index,
    "frontUrl": lambda item: file_url(item.front),
    "enhancedUrl": lambda item: file_url(item.enhanced),
    # A lone back is shown once, as the picture.
    "backUrl": lambda item: "" if item.back_only else file_url(item.back),
    "hasEnhanced": lambda item: item.enhanced is not None,
    "hasBack": lambda item: item.back is not None and not item.back_only,
    "unprocessed": lambda item: item.unprocessed,
    "reason": lambda item: item.unprocessed_reason or "",
    "backOnly": lambda item: item.back_only,
    "canReviewRedEyes": lambda item: not eligibility(item),
    "reviewRedEyesReason": eligibility,
}


class PhotosModel(ItemListModel):
    """The photos written so far, in order; it only ever grows until a new scan resets it."""

    FIELDS = _FIELDS

    @Slot(int, result="QVariantMap")
    def get(self, row: int) -> dict[str, object]:
        """Everything QML shows of one photo, for the large view; empty without such a row."""
        if not 0 <= row < len(self._items):
            return {}
        return {name: value(self._items[row]) for name, value in self.FIELDS.items()}
