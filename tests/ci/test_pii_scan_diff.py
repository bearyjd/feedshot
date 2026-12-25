"""tools/ci/pii_scan_diff.sh, run on a throwaway git repository."""

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "tools" / "ci" / "pii_scan_diff.sh"
# Built from parts so that this file holds no forbidden text itself.
LAN = "192." + "168.1.20"
HOME = "/home/" + "user/Pictures"
SECRET = "SERIAL" + "-12345"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=repo,
        check=True,
        capture_output=True,
    )


def _scan(
    repo: Path, extra: Path | None = None, *, base: str = "base"
) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k != "FASTFOTO_PII_EXTRA_FILE"}
    if extra is not None:
        env["FASTFOTO_PII_EXTRA_FILE"] = str(extra)
    return subprocess.run(
        ["sh", str(SCRIPT), base],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "a.txt").write_text(f"{LAN} already here\n")
    _git(tmp_path, "add", "a.txt")
    _git(tmp_path, "commit", "-q", "-m", "base")
    _git(tmp_path, "tag", "base")
    return tmp_path


def _commit(repo: Path, text: str) -> None:
    (repo / "b.txt").write_text(text)
    _git(repo, "add", "b.txt")
    _git(repo, "commit", "-q", "-m", "change")


def test_clean_diff_passes_and_old_lines_are_ignored(repo: Path) -> None:
    _commit(repo, "nothing private\n")
    result = _scan(repo)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("text", [f"ip {LAN}\n", f"path {HOME}\n"])
def test_added_private_text_fails(repo: Path, text: str) -> None:
    _commit(repo, text)
    result = _scan(repo)
    assert result.returncode == 1
    assert "b.txt" not in result.stdout


def test_extra_patterns_come_from_the_named_file(repo: Path, tmp_path_factory) -> None:
    extra = tmp_path_factory.mktemp("extra") / "patterns"
    extra.write_text(f"\n{SECRET}\n")
    _commit(repo, f"unit {SECRET}\n")
    assert _scan(repo).returncode == 0
    assert _scan(repo, extra).returncode == 1


def test_unreadable_extra_file_is_an_error(repo: Path, tmp_path_factory) -> None:
    _commit(repo, "fine\n")
    assert _scan(repo, tmp_path_factory.mktemp("x") / "missing").returncode == 66


def test_requires_one_argument(repo: Path) -> None:
    result = subprocess.run(["sh", str(SCRIPT)], cwd=repo, capture_output=True, check=False)
    assert result.returncode == 64


def test_an_empty_diff_passes(repo: Path) -> None:
    result = _scan(repo)
    assert result.returncode == 0, result.stderr
    assert "no hits in 0 added lines" in result.stdout


def test_an_unknown_base_is_an_error(repo: Path) -> None:
    _commit(repo, f"ip {LAN}\n")
    result = _scan(repo, base="no-such-tag")
    assert result.returncode not in (0, 1)
    assert "no hits" not in result.stdout


def test_an_invalid_extra_pattern_is_an_error(repo: Path, tmp_path_factory) -> None:
    extra = tmp_path_factory.mktemp("extra") / "patterns"
    extra.write_text("foo(\n")
    _commit(repo, f"ip {LAN}\n")
    result = _scan(repo, extra)
    assert result.returncode not in (0, 1)
    assert "no hits" not in result.stdout


def test_an_extra_file_that_cannot_be_searched_is_an_error(repo: Path, tmp_path_factory) -> None:
    _commit(repo, "fine\n")
    result = _scan(repo, tmp_path_factory.mktemp("a-folder"))
    assert result.returncode not in (0, 1)


def test_an_extra_file_with_only_blank_lines_adds_no_pattern(repo: Path, tmp_path_factory) -> None:
    extra = tmp_path_factory.mktemp("extra") / "patterns"
    extra.write_text("\n  \n")
    _commit(repo, "fine\n")
    result = _scan(repo, extra)
    assert result.returncode == 0, result.stderr


def test_an_extra_file_with_crlf_line_endings_still_matches(repo: Path, tmp_path_factory) -> None:
    extra = tmp_path_factory.mktemp("extra") / "patterns"
    extra.write_bytes(f"other-value\r\n{SECRET}\r\nlast-value\r\n".encode())
    _commit(repo, f"unit {SECRET} in the middle\n")
    result = _scan(repo, extra)
    assert result.returncode == 1
    assert SECRET in result.stderr


def test_blank_crlf_lines_in_the_extra_file_add_no_pattern(repo: Path, tmp_path_factory) -> None:
    extra = tmp_path_factory.mktemp("extra") / "patterns"
    extra.write_bytes(f"\r\n{SECRET}\r\n  \r\n\r\n".encode())
    _commit(repo, "fine\n")
    result = _scan(repo, extra)
    assert result.returncode == 0, result.stderr


def test_an_extra_file_with_a_byte_order_mark_still_matches(repo: Path, tmp_path_factory) -> None:
    extra = tmp_path_factory.mktemp("extra") / "patterns"
    extra.write_bytes(f"{SECRET}\r\n".encode("utf-8-sig"))
    _commit(repo, f"unit {SECRET} in the middle\n")
    assert _scan(repo, extra).returncode == 1


def test_a_first_line_with_only_a_byte_order_mark_adds_no_pattern(
    repo: Path, tmp_path_factory
) -> None:
    extra = tmp_path_factory.mktemp("extra") / "patterns"
    extra.write_bytes(f"\r\n{SECRET}\r\n".encode("utf-8-sig"))
    _commit(repo, "fine\n")
    result = _scan(repo, extra)
    assert result.returncode == 0, result.stderr


def test_a_run_from_a_subfolder_scans_the_whole_repository(repo: Path) -> None:
    _commit(repo, f"ip {LAN}\n")
    subfolder = repo / "packaging"
    subfolder.mkdir()
    assert _scan(subfolder).returncode == 1


def test_a_relative_extra_file_is_found_from_the_callers_folder(repo: Path) -> None:
    _commit(repo, f"unit {SECRET}\n")
    subfolder = repo / "packaging"
    subfolder.mkdir()
    (subfolder / "patterns").write_text(f"{SECRET}\n")
    assert _scan(subfolder, Path("patterns")).returncode == 1


def test_a_private_value_on_a_line_that_is_not_utf8_is_found(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LC_ALL", "C.UTF-8")
    (repo / "b.txt").write_bytes(b"caf\xe9 " + f"{LAN}\n".encode())
    _git(repo, "add", "b.txt")
    _git(repo, "commit", "-q", "-m", "change")
    result = _scan(repo)
    assert result.returncode == 1
    assert LAN in result.stderr


def test_an_extra_pattern_that_is_not_utf8_is_not_dropped(
    repo: Path, tmp_path_factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LC_ALL", "C.UTF-8")
    extra = tmp_path_factory.mktemp("extra") / "patterns"
    extra.write_bytes(b"caf\xe9\n")
    (repo / "b.txt").write_bytes(b"caf\xe9\n")
    _git(repo, "add", "b.txt")
    _git(repo, "commit", "-q", "-m", "change")
    assert _scan(repo, extra).returncode != 0


def test_an_added_line_that_starts_with_plus_signs_is_scanned(repo: Path) -> None:
    _commit(repo, f"++ {LAN}\n")
    result = _scan(repo)
    assert result.returncode == 1
    assert LAN in result.stderr


def test_the_file_headers_are_not_scanned(repo: Path) -> None:
    for name in ("b.txt", "c.txt"):
        (repo / f"{LAN}-{name}").write_text("fine\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "change")
    result = _scan(repo)
    assert result.returncode == 0, result.stderr
    assert "no hits in 2 added lines" in result.stdout


def test_a_configured_diff_program_does_not_hide_the_lines(repo: Path) -> None:
    _git(repo, "config", "diff.external", "true")
    _commit(repo, f"ip {LAN}\n")
    assert _scan(repo).returncode == 1
