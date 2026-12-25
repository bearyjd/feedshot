"""How long the steps up to the first page took the last time, for the settings page."""

from dataclasses import dataclass, replace

from fastfoto_linux.session import StartTiming


@dataclass(frozen=True)
class StartTimes:
    """Seconds per step; None for a step that has not been measured."""

    wake_s: float | None = None
    check_s: float | None = None
    connect_s: float | None = None
    first_page_s: float | None = None

    def with_wake(self, seconds: float | None) -> "StartTimes":
        return self if seconds is None else replace(self, wake_s=seconds)

    def with_scan(self, timing: StartTiming | None) -> "StartTimes":
        """The steps of a scan that got to a page; any other result changes nothing."""
        if timing is None:
            return self
        return StartTimes(self.wake_s, timing.check_s, timing.connect_s, timing.first_page_s)

    @property
    def texts(self) -> dict[str, str]:
        """What the page shows: a number of seconds, empty for a step that was not measured."""
        steps = {
            "wake": self.wake_s,
            "check": self.check_s,
            "connect": self.connect_s,
            "firstPage": self.first_page_s,
        }
        return {name: "" if value is None else f"{value:.1f}" for name, value in steps.items()}
