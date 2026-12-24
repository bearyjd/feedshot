"""The base of the list models: a tuple of items, and a table of what each QML role shows."""

from collections.abc import Callable, Mapping, Sequence
from typing import Any, ClassVar

from PySide6.QtCore import (
    QAbstractListModel,
    QByteArray,
    QModelIndex,
    QPersistentModelIndex,
    Qt,
)

Index = QModelIndex | QPersistentModelIndex
FIRST_ROLE = Qt.ItemDataRole.UserRole + 1


class ItemListModel(QAbstractListModel):
    """One row per item. A subclass gives ``FIELDS``: role name to a function of the item, in role
    order. Only the role that is asked for is worked out, at the time it is read."""

    FIELDS: ClassVar[Mapping[str, Callable[[Any], object]]] = {}

    def __init__(self, parent: object = None) -> None:
        super().__init__(parent)
        self._items: Sequence[Any] = ()

    def rowCount(self, parent: Index | None = None) -> int:
        return 0 if parent is not None and parent.isValid() else len(self._items)

    def data(self, index: Index, role: int = Qt.ItemDataRole.DisplayRole) -> object:
        row = index.row()
        if not index.isValid() or not 0 <= row < len(self._items):
            return None
        fields = tuple(self.FIELDS.values())
        number = role - FIRST_ROLE
        return fields[number](self._items[row]) if 0 <= number < len(fields) else None

    def roleNames(self) -> dict[int, QByteArray]:
        return {
            FIRST_ROLE + number: QByteArray(name.encode())
            for number, name in enumerate(self.FIELDS)
        }

    def set_items(self, items: tuple[Any, ...]) -> None:
        """Show ``items``: new rows are appended when the old ones are still the start of them."""
        old = self._items
        if items == old:
            return
        if len(items) > len(old) and items[: len(old)] == old:
            self.beginInsertRows(QModelIndex(), len(old), len(items) - 1)
            self._items = items
            self.endInsertRows()
        else:
            self.beginResetModel()
            self._items = items
            self.endResetModel()
