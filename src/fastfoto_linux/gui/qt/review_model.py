"""Incremental review rows: edit, filter and move without resetting the grid."""

from collections.abc import Callable

from PySide6.QtCore import QModelIndex, Slot

from fastfoto_linux.gui.qt.list_model import ItemListModel
from fastfoto_linux.gui.qt.photos_model import file_url
from fastfoto_linux.gui.review import ReviewItem

_FIELDS: dict[str, Callable[[ReviewItem], object]] = {
    "number": lambda item: item.number,
    "orderIndex": lambda item: item.order_index,
    "thumbUrl": lambda item: file_url(item.thumb),
    "included": lambda item: item.included,
    "turns": lambda item: item.turns,
    "flags": lambda item: list(item.flags),
    "flagText": lambda item: item.flag_text,
    "marks": lambda item: [
        {"x0": box.x0, "y0": box.y0, "x1": box.x1, "y1": box.y1} for box in item.marks
    ],
    "startsPart": lambda item: item.starts_part,
    "part": lambda item: item.part,
    "dropped": lambda item: item.dropped,
    "colourPolicy": lambda item: item.colour_policy,
    "colourMode": lambda item: item.colour_mode,
    "colourReason": lambda item: item.colour_reason,
    "colourOverride": lambda item: item.colour_override,
    "colourText": lambda item: item.colour_text,
    "cleanupOverride": lambda item: item.cleanup_override,
    "cleanupText": lambda item: item.cleanup_text,
    "cropped": lambda item: item.cropped,
    "despeckleText": lambda item: item.despeckle_text,
    "deskewText": lambda item: item.deskew_text,
    "toCheck": lambda item: item.to_check,
}


class ReviewModel(ItemListModel):
    FIELDS = _FIELDS

    def __init__(self, parent: object = None) -> None:
        super().__init__(parent)
        self._items: list[ReviewItem] = []

    @Slot(int, result="QVariantMap")
    def get(self, row: int) -> dict[str, object]:
        if not 0 <= row < len(self._items):
            return {}
        return {name: value(self._items[row]) for name, value in self.FIELDS.items()}

    def set_items(self, items: tuple[ReviewItem, ...]) -> None:
        wanted = {item.number for item in items}
        for row in range(len(self._items) - 1, -1, -1):
            if self._items[row].number not in wanted:
                self.beginRemoveRows(QModelIndex(), row, row)
                self._items.pop(row)
                self.endRemoveRows()
        for row, item in enumerate(items):
            old = next(
                (i for i, previous in enumerate(self._items) if previous.number == item.number), -1
            )
            if old == -1:
                self.beginInsertRows(QModelIndex(), row, row)
                self._items.insert(row, item)
                self.endInsertRows()
            elif old != row:
                self.beginMoveRows(QModelIndex(), old, old, QModelIndex(), row)
                self._items.insert(row, self._items.pop(old))
                self.endMoveRows()
            if self._items[row] != item:
                self._items[row] = item
                self.dataChanged.emit(
                    self.index(row, 0), self.index(row, 0), list(self.roleNames())
                )
