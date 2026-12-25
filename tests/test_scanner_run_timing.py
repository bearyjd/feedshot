"""``run_scan`` says how long connecting and the first page took."""

import logging
from pathlib import Path

import pytest

from fastfoto_linux.scanner.job import ScanJob
from fastfoto_linux.scanner.run import run_scan
from tests._fake_scanimage import fake_env, install

DEVICE = "epsonds:libusb:001:002"
PAGE_S = 0.3
SLACK_S = 10.0  # a loaded machine; what matters is which step the delay is counted in


@pytest.fixture
def job(tmp_path: Path) -> ScanJob:
    return ScanJob(device=DEVICE, output_dir=tmp_path / "raw")


def test_connecting_and_the_first_page_are_timed_apart(tmp_path: Path, job: ScanJob) -> None:
    result = run_scan(job, env=fake_env(install(tmp_path / "bin"), pages=3, page_delay_s=PAGE_S))

    assert result.connect_s is not None
    assert result.first_page_s is not None
    assert 0 < result.connect_s < SLACK_S
    assert PAGE_S * 0.9 <= result.first_page_s < SLACK_S


def test_the_times_are_logged_without_the_device_or_a_path(
    tmp_path: Path, job: ScanJob, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="fastfoto_linux")

    run_scan(job, env=fake_env(install(tmp_path / "bin"), pages=1))

    (line,) = [r.getMessage() for r in caplog.records if "first page" in r.getMessage()]
    assert "connect" in line
    assert DEVICE not in line
    assert str(tmp_path) not in line
