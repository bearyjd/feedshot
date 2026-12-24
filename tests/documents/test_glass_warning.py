"""Dirt on the scanner's glass is told once, on the command line, in the review and in the app."""

from pathlib import Path

import pytest

from fastfoto_linux.cli.doc_summary import print_document_summary
from fastfoto_linux.documents import DocumentResult, OcrOutcome, OcrStatus
from fastfoto_linux.documents.write import PartResult
from fastfoto_linux.gui.documents import items_from_document
from fastfoto_linux.gui.review import ReviewState, review_summary
from tests.documents.test_glass_line import _draft


def _result(lines: tuple[int, ...], parts: int = 1) -> DocumentResult:
    made = tuple(
        PartResult(Path(f"/out/Doc_{n}.pdf"), "Doc", 2, OcrOutcome(OcrStatus.SKIPPED))
        for n in range(parts)
    )
    return DocumentResult(8, (), made, (), lines)


def test_the_command_line_says_to_clean_the_glass(capsys: pytest.CaptureFixture[str]) -> None:
    print_document_summary(_result((1, 3, 7)), install_hint="")
    captured = capsys.readouterr()
    assert "clean the scanner's glass" in captured.err
    assert "pages 1, 3, 7" in captured.err
    assert "glass" not in captured.out


def test_a_clean_scan_says_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    print_document_summary(_result(()), install_hint="")
    assert capsys.readouterr().err == ""


def test_the_app_tells_it_with_the_first_pdf_only() -> None:
    first, second = items_from_document(_result((1, 3, 7), parts=2))
    assert "Clean the scanner's glass" in first.glass_text
    assert "1, 3, 7" in first.glass_text
    assert second.glass_text == ""


def test_the_review_says_it_before_the_pdf_is_saved() -> None:
    assert "clean the scanner's glass" in review_summary(ReviewState(_draft({1, 3, 5})))
    assert "glass" not in review_summary(ReviewState(_draft({1})))
