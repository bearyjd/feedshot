"""A session's result carries how long the steps up to the first page took."""

import logging

import pytest

from fastfoto_linux.scanner import ScannerStuckError, ScanResult
from fastfoto_linux.session import StartTiming, run_session
from tests.cli.fakes import DEVICE
from tests.process_helpers import plain_sheet
from tests.session.conftest import make_request, run

CONNECT_S = 1.5
FIRST_PAGE_S = 4.0


def timed(transport):
    def scan(job, **options):
        pages = transport.run_scan(job, **options).pages
        return ScanResult(pages, connect_s=CONNECT_S, first_page_s=FIRST_PAGE_S)

    return scan


def test_the_result_has_the_time_of_every_step(out, transport) -> None:
    transport.sheets = [plain_sheet(0)]

    session = run_session(
        make_request(out), scan=timed(transport), precheck=lambda device, **_: None
    )

    assert session.timing is not None
    assert session.timing.check_s is not None
    assert session.timing.check_s >= 0
    assert (session.timing.connect_s, session.timing.first_page_s) == (CONNECT_S, FIRST_PAGE_S)


def test_a_check_that_was_skipped_has_no_time(out, transport) -> None:
    transport.sheets = [plain_sheet(0)]

    session = run_session(make_request(out), scan=timed(transport))  # the tests switch it off

    assert session.timing == StartTiming(None, CONNECT_S, FIRST_PAGE_S)


def test_a_scan_that_never_started_has_no_times(out, transport) -> None:
    def stuck(device, **_options):
        raise ScannerStuckError

    assert run(make_request(out), transport, precheck=stuck).timing is None


def test_the_check_is_logged_for_the_verbose_command(
    out, transport, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="fastfoto_linux")
    transport.sheets = [plain_sheet(0)]

    run(make_request(out), transport, precheck=lambda device, **_: None)

    (line,) = [r.getMessage() for r in caplog.records if "scanner check took" in r.getMessage()]
    assert DEVICE not in line
