"""The check before a scan: find out whether the scanner answers, and free it when it does not.

A scanner that stays silent is only sent filler when there is evidence that the silence is the
stuck session of our own failed send: a note (see ``unclean``) that our last scan on this very USB
address ended in an I/O error, a kill or a crash. Without it the silence may be another
device's session, over Wi-Fi.
"""

import logging
import os
import re
import threading
import time
from collections.abc import Callable, Mapping
from typing import Any

from fastfoto_linux.scanner import recovery, unclean
from fastfoto_linux.scanner.errors import ScanCancelledError, ScannerStuckError
from fastfoto_linux.scanner.libusb import (
    CheckUnavailableError,
    LibusbUnavailableError,
    open_scanner,
)
from fastfoto_linux.scanner.unstick import ensure_ready, wake_up

logger = logging.getLogger(__name__)

SKIP_ENV_VAR = "FF680W_NO_PRECHECK"
FORCE_ENV_VAR = "FF680W_FORCE_UNSTICK"  # a last resort: filler for a silent scanner without a note
WAKE_NOTICE_S = 0.5  # an awake scanner answers at once; a wake longer than this is shown
_USB_DEVICE = re.compile(r"epsonds:libusb:([0-9]{1,3}):([0-9]{1,3})")


def usb_address(device: str) -> tuple[int, int] | None:
    """(bus, address) of a SANE name like ``epsonds:libusb:001:004``, None for anything else."""
    match = _USB_DEVICE.fullmatch(device)
    return None if match is None else (int(match.group(1)), int(match.group(2)))


def precheck_applies(device: str, env: Mapping[str, str]) -> bool:
    """True for a USB scanner unless ``FF680W_NO_PRECHECK=1`` turns the check off."""
    return usb_address(device) is not None and env.get(SKIP_ENV_VAR) != "1"


def wake_scanner(  # noqa: PLR0913 - keyword-only knobs, most of them test seams
    device: str,
    *,
    env: Mapping[str, str] | None = None,
    cancel: threading.Event | None = None,
    opener: Callable[..., Any] | None = None,
    clock: Callable[[], float] = time.monotonic,
    on_slow: Callable[[], None] | None = None,
) -> bool:
    """Wake the SANE device ``device`` ahead of a scan; True when it answered.

    Only a hello and the goodbye that ends the session are sent, which moves no paper, and never
    filler, not even with ``FF680W_FORCE_UNSTICK=1``. A scanner our last scan may have left stuck
    (see ``unclean``) is not spoken to: freeing it is the business of ``check_scanner``, and the
    note stays for it. False too where the check does not apply or cannot be made. Raises what
    ``check_scanner`` raises. ``on_slow()`` is called once, after ``WAKE_NOTICE_S``.
    """
    environ = os.environ if env is None else env
    address = usb_address(device)
    if address is None or not precheck_applies(device, environ):
        return False
    recovery.require_address_ready(*address)
    if unclean.is_marked(*address):
        logger.debug("the last scan ended badly; the scanner is left to the check before a scan")
        return False
    open_ = open_scanner if opener is None else opener
    try:
        with open_(*address) as transport:
            wake_up(
                transport, cancel=cancel, clock=clock, on_slow=on_slow, slow_after_s=WAKE_NOTICE_S
            )
    except CheckUnavailableError as exc:
        logger.debug("the scanner could not be woken: %s", exc)
        return False
    return True


def check_scanner(  # noqa: PLR0913 - keyword-only knobs, most of them test seams
    device: str,
    *,
    env: Mapping[str, str] | None = None,
    cancel: threading.Event | None = None,
    opener: Callable[..., Any] | None = None,
    clock: Callable[[], float] = time.monotonic,
    on_slow: Callable[[], None] | None = None,
) -> None:
    """Run the check for the SANE device ``device``; returns normally when scanning may go on.

    Only a USB scanner is checked (never ``--net``), and not when ``FF680W_NO_PRECHECK=1``.
    Raises ScannerInUseError, ScannerStuckError, ScannerDisconnectedError or ScanCancelledError;
    every other problem (libusb missing, no access) is logged and means "go on without the
    check". Everything is released and closed before this returns, so scanimage can open the
    scanner afterwards. A scanner that answers clears the note about an abnormal end.
    ``opener`` replaces ``open_scanner`` (for tests); ``env`` defaults to the process's;
    ``on_slow()`` is called once if the check runs long.
    """
    environ = os.environ if env is None else env
    address = usb_address(device)
    if address is not None:
        recovery.require_address_ready(*address)
    if address is None or not precheck_applies(device, environ):
        return
    if cancel is not None and cancel.is_set():
        raise ScanCancelledError("scan cancelled before the scanner was checked")
    allow_filler = environ.get(FORCE_ENV_VAR) == "1" or unclean.is_marked(*address)
    open_ = open_scanner if opener is None else opener
    try:
        with open_(*address) as transport:
            result = ensure_ready(
                transport, cancel=cancel, clock=clock, allow_filler=allow_filler, on_slow=on_slow
            )
    except ScannerStuckError:
        if not allow_filler:
            logger.info(
                "the scanner is silent, but nothing says that our own last scan left it stuck, "
                "so no filler was sent (%s=1 sends it anyway, as a last resort)",
                FORCE_ENV_VAR,
            )
        raise
    except LibusbUnavailableError as exc:
        logger.debug("libusb is not available (%s); scanning without the check", exc)
        return
    except CheckUnavailableError as exc:
        logger.info("the scanner could not be checked (%s); scanning without the check", exc)
        return
    unclean.clear()
    logger.debug("the scanner check ended: %s", result.outcome)
