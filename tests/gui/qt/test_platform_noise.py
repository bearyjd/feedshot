"""Only Kirigami's own known warnings are ignored; the same warning from the app's QML is not."""

import pytest

from tests.gui.qt.platform_noise import ICON_THEME, PlatformNoise

PAGE_ROW = "file:///usr/lib64/qt6/qml/org/kde/kirigami/controls/PageRow.qml:1061:25"
GRADIENT = "    QQuickRectangle::gradient"


def report(place: str) -> str:
    return f"QQmlExpression: Expression {place} depends on non-bindable properties:"


def shown(*lines: str) -> list[str]:
    noise = PlatformNoise()
    return [line for line in lines if not noise.hides(line)]


def test_the_page_row_report_is_ignored_with_all_its_property_lines() -> None:
    assert shown(ICON_THEME, report(PAGE_ROW), GRADIENT, GRADIENT, report(PAGE_ROW), GRADIENT) == []


@pytest.mark.parametrize(
    "place",
    [
        "file:///src/fastfoto_linux/gui/qml/Main.qml:20:5",
        "file:///src/fastfoto_linux/gui/qml/PageRow.qml:20:5",
        "file:///usr/lib64/qt6/qml/org/kde/kirigami/controls/Page.qml:20:5",
    ],
)
def test_the_same_report_about_another_file_is_shown_whole(place: str) -> None:
    lines = [report(place), GRADIENT]
    assert shown(*lines) == lines
    assert shown(report(PAGE_ROW), GRADIENT, *lines) == lines


def test_a_property_line_is_ignored_only_right_after_the_page_row_report() -> None:
    other = "file:///src/fastfoto_linux/gui/qml/Main.qml:20:5: TypeError: null"
    assert shown(GRADIENT) == [GRADIENT]
    assert shown(report(PAGE_ROW), other, GRADIENT) == [other, GRADIENT]


def test_another_warning_from_page_row_is_shown() -> None:
    warning = f"{PAGE_ROW}: TypeError: Cannot read property 'width' of null"
    assert shown(warning) == [warning]
