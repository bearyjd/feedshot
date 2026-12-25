"""The worker's jobs and the early wake share one scanner."""

import threading
from pathlib import Path
from typing import Any

import pytest

from fastfoto_linux.gui.docform import DocumentForm
from fastfoto_linux.gui.doctools import DocumentTools
from fastfoto_linux.gui.form import ScanForm
from fastfoto_linux.gui.power import PowerResult, PowerTools
from fastfoto_linux.gui.worker import Worker
from fastfoto_linux.scanner import (
    ScannerInUseError,
    ScannerNotFoundError,
    ScannerStuckError,
    ScanTarget,
    precheck,
)
from fastfoto_linux.scanner.errors import NO_ANSWER_MESSAGE
from fastfoto_linux.scanner.power import PowerChanges
from fastfoto_linux.session import DocumentSessionResult, SessionResult, Stage
from tests.cli.fakes import DEVICE
from tests.gui.doc_helpers import DocRecordingSink
from tests.gui.helpers import RecordingSink, ScriptedSession
from tests.gui.power_helpers import SCANNER, snapshot
from tests.gui.test_waker import Hello

WAIT = 5.0
SCANNER_JOBS = ["scan", "scan_documents", "read_power", "apply_power"]


@pytest.fixture(autouse=True)
def check_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(precheck.SKIP_ENV_VAR, raising=False)


class DeskSink(DocRecordingSink):
    def on_power(self, result: PowerResult) -> None:
        self.events = [event for event in self.events if event[0] != "power"]  # the latest only
        self._add("power", result)


class Desk:
    """A worker whose every way to the scanner notes whether the wake was still using it."""

    def __init__(self, out: Path, hello: Hello) -> None:
        self.out, self.hello, self.sink = out, hello, DeskSink()
        self.overlaps: list[bool] = []
        self.scripted = ScriptedSession(out, photos=1)
        self.worker = Worker(
            self.sink,
            discover=lambda: ScanTarget(device=DEVICE),
            session=self._photos,
            documents=DocumentTools(session=self._documents),
            power=PowerTools(read=self._power, apply=self._power),
            wake=hello,
        )

    def _photos(self, request: Any, **hooks: Any) -> Any:
        self.overlaps.append(self.hello.running)
        return self.scripted(request, **hooks)

    def _documents(self, request: Any, **hooks: Any) -> Any:
        self.overlaps.append(self.hello.running)
        return DocumentSessionResult()

    def _power(self, *args: Any, **hooks: Any) -> Any:
        self.overlaps.append(self.hello.running)
        return snapshot()

    def start(self, job: str) -> None:
        if job == "scan":
            self.worker.scan(ScanForm(output_folder=str(self.out)))
        elif job == "scan_documents":
            form = DocumentForm(name="Letter", searchable=False)
            self.worker.scan_documents(form, str(self.out), ocr_available=False)
        elif job == "read_power":
            self.worker.read_power()
        else:
            self.worker.apply_power(SCANNER, PowerChanges(sleep_minutes=20))

    def waking(self) -> None:
        self.worker.wake()
        assert self.hello.entered.wait(WAIT)


@pytest.mark.parametrize("job", SCANNER_JOBS)
def test_a_scanner_job_started_during_a_wake_runs_once_it_has_ended(out: Path, job: str) -> None:
    desk = Desk(out, Hello(hold=True, slow=True))
    desk.waking()

    desk.start(job)
    assert desk.overlaps == []
    desk.hello.release.set()
    desk.worker.join(WAIT)

    assert desk.overlaps == [False]


@pytest.mark.parametrize("job", ["scan", "scan_documents"])
def test_an_early_scan_says_that_it_waits_and_can_be_cancelled(out: Path, job: str) -> None:
    desk = Desk(out, Hello(hold=True, slow=True))
    waits = threading.Event()
    desk.sink.on_stage = lambda stage: waits.set() if stage is Stage.WAITING else None  # type: ignore[method-assign]
    desk.waking()
    desk.start(job)
    assert waits.wait(WAIT)

    desk.worker.cancel()
    assert desk.sink.finished.wait(1.0)

    result = desk.sink.value("finished")
    assert isinstance(result, SessionResult if job == "scan" else DocumentSessionResult)
    assert result.cancelled
    assert desk.overlaps == []
    assert desk.hello.running
    desk.worker.stop_wake()
    desk.worker.join(WAIT)


def test_a_wake_does_not_make_the_worker_busy(out: Path) -> None:
    desk = Desk(out, Hello(hold=True))
    desk.waking()

    assert not desk.worker.busy
    assert desk.worker.alive  # its thread still reports to the window
    desk.worker.stop_wake()
    desk.worker.join(WAIT)
    assert not desk.worker.alive


def test_a_scanner_that_was_found_is_woken(out: Path) -> None:
    desk = Desk(out, Hello())

    desk.worker.check()
    assert desk.hello.entered.wait(WAIT)
    desk.worker.join(WAIT)

    assert desk.sink.names[0] == "scanner"
    assert desk.hello.devices == [DEVICE]


def test_a_scanner_that_was_not_found_is_not_woken(out: Path) -> None:
    hello, sink = Hello(), RecordingSink()

    def missing() -> ScanTarget:
        raise ScannerNotFoundError("none")

    worker = Worker(sink, discover=missing, wake=hello)
    worker.check()
    worker.join(WAIT)

    assert hello.devices == []


def test_a_wake_that_fails_reports_no_error(out: Path) -> None:
    desk = Desk(out, Hello(error=ScannerStuckError()))

    desk.worker.wake()
    desk.worker.join(WAIT)

    assert desk.sink.names == ["wake"]


def test_a_scanner_just_scanned_with_is_not_woken_again(out: Path) -> None:
    desk = Desk(out, Hello())
    desk.start("scan")
    desk.worker.join(WAIT)

    desk.worker.wake()
    desk.worker.join(WAIT)

    assert desk.hello.devices == []


def test_a_scanner_that_needs_a_restart_is_not_woken(out: Path) -> None:
    desk = Desk(out, Hello())
    desk.worker._power_recovery.required = True

    desk.worker.wake()
    desk.worker.join(WAIT)

    assert desk.hello.devices == []


@pytest.mark.parametrize("job", ["scan", "scan_documents"])
def test_an_early_scan_is_told_at_once_that_the_scanner_did_not_answer(out: Path, job: str) -> None:
    desk = Desk(out, Hello(hold=True, slow=True, error=ScannerStuckError()))
    desk.waking()
    desk.start(job)
    desk.hello.release.set()
    desk.worker.join(WAIT)

    result = desk.sink.value("finished")
    assert isinstance(result.error, ScannerStuckError)
    assert str(result.error) == NO_ANSWER_MESSAGE
    assert desk.overlaps == []  # the same long wait is not gone through twice


def test_a_forced_unstick_is_still_left_to_the_check_before_the_scan(
    out: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(precheck.FORCE_ENV_VAR, "1")
    desk = Desk(out, Hello(hold=True, error=ScannerStuckError()))
    desk.waking()
    desk.start("scan")
    desk.hello.release.set()
    desk.worker.join(WAIT)

    assert desk.overlaps == [False]


@pytest.mark.parametrize("error", [ScannerInUseError(), ScannerNotFoundError("gone")])
def test_after_a_wake_that_failed_quickly_the_scan_looks_for_itself(
    out: Path, error: Exception
) -> None:
    desk = Desk(out, Hello(hold=True, error=error))
    desk.waking()
    desk.start("scan")
    desk.hello.release.set()
    desk.worker.join(WAIT)

    assert desk.overlaps == [False]


@pytest.mark.parametrize("job", ["read_power", "apply_power"])
def test_settings_are_only_read_once_a_scanner_that_was_silent_answers(out: Path, job: str) -> None:
    """A late answer to the wake would be taken for the answer to the first settings command."""
    desk = Desk(out, Hello(error=ScannerStuckError()))
    desk.worker.wake()
    desk.worker.join(WAIT)

    desk.start(job)
    desk.worker.join(WAIT)
    assert desk.overlaps == []
    assert isinstance(desk.sink.value("power").error, ScannerStuckError)

    desk.hello.error = None
    desk.start(job)
    desk.worker.join(WAIT)
    assert desk.overlaps == [False]
    assert len(desk.hello.devices) == 3

    desk.start(job)
    desk.worker.join(WAIT)
    assert len(desk.hello.devices) == 3  # it answers: no more hellos
