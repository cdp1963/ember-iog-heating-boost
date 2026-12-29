"""Pure policy: no I/O, Home Assistant imports, or hardware commands.

The tariff decision is distinct from the thermostat's physical state. In
particular, a future EV dispatch is never evidence of cheap electricity.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from math import isfinite

from .const import CUTOFF_SECONDS, MAX_TARGET, MIN_TARGET

DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def number(value):
    """Reject missing, NaN and infinite values rather than guessing."""
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if isfinite(result) else None


def bounded(value, low, high):
    value, low, high = number(value), number(low), number(high)
    return (
        value is not None
        and low is not None
        and high is not None
        and low <= value <= high
    )


def close(actual, desired):
    actual, desired = number(actual), number(desired)
    return actual is not None and desired is not None and abs(actual - desired) <= 0.1


def schedule_target(attributes, now: datetime):
    """Resolve the last elapsed EPH programme period, including yesterday.

    A malformed latest period must not silently fall back to an older target.
    A missing schedule blocks new overrides and requires manual verification
    rather than blindly restoring a remembered temperature.
    """
    schedule = attributes.get("schedule")
    if not isinstance(schedule, Mapping):
        return None
    latest, target = -2880, None
    for day, offset in (
        (DAYS[(now.weekday() - 1) % 7], -1440),
        (DAYS[now.weekday()], 0),
    ):
        periods = schedule.get(day)
        if not isinstance(periods, Mapping):
            continue
        for i in range(1, 7):
            clock = periods.get(f"p{i}")
            if not isinstance(clock, str) or len(clock) != 5 or clock[2] != ":":
                continue
            try:
                hour, minute = int(clock[:2]), int(clock[3:])
            except ValueError:
                continue
            if not (0 <= hour <= 23 and 0 <= minute <= 59):
                continue
            position = hour * 60 + minute + offset
            if latest < position <= now.hour * 60 + now.minute:
                latest, target = position, number(periods.get(f"t{i}"))
    return (
        target
        if bounded(target, attributes.get("min_temp"), attributes.get("max_temp"))
        else None
    )


@dataclass(frozen=True)
class Snapshot:
    """One fresh read of thermostat, confirmed tariff and user guards."""

    cheap: bool
    remaining: float | None
    enabled: bool
    owned: bool
    blocked: bool
    hvac: str
    preset: str | None
    auto: str
    boost: str
    presets: tuple
    actual_target: float | None
    schedule: float | None
    target: float
    minimum: float
    valid_target: bool
    allow_unknown: bool
    paused: bool
    away: bool

    def eligibility(self):
        """Return an explanatory reason, or None if boosting is eligible."""
        if not self.enabled:
            return "disabled"
        if not self.cheap:
            return "not_cheap"
        if self.blocked:
            return "manual_or_completed_window"
        if self.paused or self.away:
            return "paused_or_away"
        if (
            self.hvac != "heat"
            or self.auto not in self.presets
            or self.boost not in self.presets
            or self.auto == self.boost
            or self.preset not in (self.auto, self.boost)
        ):
            return "thermostat_unavailable_or_unsupported"
        if (
            self.schedule is None
            or not self.valid_target
            or not bounded(self.target, MIN_TARGET, MAX_TARGET)
            or not bounded(self.minimum, 0, 720)
        ):
            return "invalid_schedule_or_settings"
        if self.target <= self.schedule:
            return "schedule_already_warmer"
        if self.remaining is None:
            if not self.allow_unknown:
                return "unknown_end"
        elif self.remaining <= CUTOFF_SECONDS:
            return "cutoff"
        elif not self.owned and self.remaining < self.minimum * 60:
            return "short_window"
        return None

    @property
    def manual(self):
        """Explicit manual Off and unrelated presets must take precedence."""
        return self.hvac == "off" or (
            self.hvac == "heat"
            and self.preset is not None
            and self.preset not in (self.auto, self.boost)
        )

    @property
    def can_start(self):
        # Do not lower a higher normal schedule or override a pre-existing
        # manual target in Auto. Never claim someone else's native Boost.
        return (
            self.eligibility() is None
            and not self.owned
            and self.preset == self.auto
            and close(self.actual_target, self.schedule)
            and self.schedule is not None
            and self.target > self.schedule
        )
