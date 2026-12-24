"""Documents tests never run a real ``ocrmypdf``, even on a machine that has one."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from fastfoto_linux.documents import ocr_tools
from tests import _fake_ocrmypdf as fake
from tests._numbered_folders import numbered_folders


@pytest.fixture(scope="session")
def folders_without_ocr(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    return numbered_folders(tmp_path_factory.mktemp("no-ocr"))


@pytest.fixture(autouse=True)
def no_real_ocr(folders_without_ocr: Iterator[Path], monkeypatch: pytest.MonkeyPatch) -> None:
    fake.no_ocr_on_path(next(folders_without_ocr), monkeypatch)


@pytest.fixture
def out(tmp_path: Path) -> Path:
    """An empty output folder."""
    folder = tmp_path / "out"
    folder.mkdir()
    return folder


@pytest.fixture
def on_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The only folder on PATH."""
    folder = tmp_path / "on-path"
    folder.mkdir()
    monkeypatch.setenv("PATH", str(folder))
    return folder


@pytest.fixture
def brew_bin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A Homebrew bin folder, which is not on PATH."""
    folder = tmp_path / "linuxbrew" / "bin"
    folder.mkdir(parents=True)
    folder.chmod(0o755)  # whatever the umask: a folder others can write to is not trusted
    monkeypatch.setattr(ocr_tools, "BREW_BIN", folder)
    return folder


@pytest.fixture
def brew_by_name(monkeypatch: pytest.MonkeyPatch) -> None:
    """``brew`` is looked for by its real name (tests/conftest.py gives it one nobody has)."""
    monkeypatch.setattr(ocr_tools, "BREW", "brew")


@pytest.fixture
def ostree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    marker = tmp_path / "ostree-booted"
    marker.touch()
    monkeypatch.setattr(ocr_tools, "OSTREE_MARKER", marker)


@pytest.fixture
def importable(monkeypatch: pytest.MonkeyPatch) -> None:
    """The running interpreter can import the module that stands for ocrmypdf."""
    monkeypatch.setattr(ocr_tools, "OCR_MODULE", "json")
