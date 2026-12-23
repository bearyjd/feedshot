"""The results list's model for Documents mode: one row per PDF made, with the texts QML shows."""

from collections.abc import Callable

from fastfoto_linux.gui.documents import DocumentItem
from fastfoto_linux.gui.qt.list_model import ItemListModel
from fastfoto_linux.gui.qt.photos_model import file_url

_FIELDS: dict[str, Callable[[DocumentItem], object]] = {
    "fileName": lambda item: item.file_name,
    "folder": lambda item: str(item.folder),
    "fileUrl": lambda item: file_url(item.pdf),
    "folderUrl": lambda item: file_url(item.folder),
    "pagesText": lambda item: item.pages_text,
    "droppedText": lambda item: item.dropped_text,
    "hasDropped": lambda item: bool(item.dropped),
    "searchableText": lambda item: item.searchable_text,
    "ocrWarning": lambda item: item.ocr_warning,
}


class DocumentsModel(ItemListModel):
    """The PDFs made so far, in order; it only grows until a new scan resets it."""

    FIELDS = _FIELDS
