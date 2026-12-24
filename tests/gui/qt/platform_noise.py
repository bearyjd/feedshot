"""The warnings of Kirigami's own files that say nothing about this app's QML."""

import re

# Logged once by Kirigami's icon fallback when no Plasma platform theme is loaded (a container,
# or another desktop).
ICON_THEME = 'Icon theme "breeze-internal" not found.'

# Kirigami 6.33 reads the gradient of a page's background in a binding while pages move, and a
# gradient has no change signal. Qt reports that as one message with the place of the binding and
# then one message for each such property, which names no file.
PAGE_ROW_BINDING = re.compile(
    r"QQmlExpression: Expression \S+/org/kde/kirigami/controls/PageRow\.qml:\d+:\d+ "
    r"depends on non-bindable properties:"
)
PROPERTY_LINE = re.compile(r" {4}\w+::\w+")


class PlatformNoise:
    """Recognises the known messages, fed with every warning in the order it was logged."""

    def __init__(self) -> None:
        self._in_page_row_report = False

    def hides(self, text: str) -> bool:
        """True for a known message; the same report about any other file is not one."""
        if self._in_page_row_report and PROPERTY_LINE.fullmatch(text):
            return True
        self._in_page_row_report = PAGE_ROW_BINDING.fullmatch(text) is not None
        return self._in_page_row_report or text == ICON_THEME
