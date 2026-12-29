"""Serialized Home Assistant adapter for the tariff/thermostat policy.

Every raise/boost command is preceded by a fresh state read. Ownership is
stored *before* a command, and only relinquished after manual intervention
or confirmed restoration. A delayed controller cannot be assumed to have
accepted a command merely because the service call returned.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from homeassistant.core import callback
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    ACK_SECONDS,
    DEFAULT_MINIMUM,
    DEFAULT_TARGET,
    DOMAIN,
    MAX_TARGET,
    MIN_TARGET,
)
from .policy import Snapshot, bounded, close, number, schedule_target

_LOGGER = logging.getLogger(__name__)


def timestamp(value):
    """Accept timezone-aware HA timestamps, never an unqualified local time."""
    if value is None:
        return None
    try:
        parsed = dt_util.parse_datetime(str(value))
        return parsed.timestamp() if parsed and parsed.tzinfo else None
    except (ValueError, TypeError, OverflowError):
        return None


class Controller:
    def __init__(self, hass, entry):
        self.hass, self.entry = hass, entry
        self.config = entry.data
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.data = {
            "enabled": False,
            "target": self.config.get("target", DEFAULT_TARGET),
            "minimum": self.config.get("minimum", DEFAULT_MINIMUM),
            "overnight": self.config.get("overnight", False),
            "away": self.config.get("away", False),
            "allow_unknown": self.config.get("allow_unknown", False),
            "owned": False,
            "returning": False,
            "manual_block": False,
            "completed": False,
            "last_end": None,
            "session": False,
        }
        self.status = "initializing"
        self.end = None
        self.listeners = set()
        self.unsub = []
        self.task = None
        self.dirty = False
        self.stopped = False
        self.lock = asyncio.Lock()
        self.storage_lock = asyncio.Lock()
        self.retry_at = 0.0
        self.last_cheap = False
        self.uncertain_until = 0.0

    async def restore(self):
        stored = await self.store.async_load()
        if isinstance(stored, dict):
            for key in self.data:
                if key in stored:
                    self.data[key] = stored[key]

    async def save(self, **changes):
        async with self.storage_lock:
            if any(self.data.get(k) != v for k, v in changes.items()):
                self.data.update(changes)
                await self.store.async_save(dict(self.data))
                self.publish()

    @callback
    def publish(self):
        for listener in tuple(self.listeners):
            listener()

    @callback
    def set_status(self, value):
        if self.status != value:
            self.status = value
            self.publish()

    async def set_setting(self, key, value):
        """Persist UI changes before re-evaluating the thermostat."""
        if key == "target" and not bounded(value, MIN_TARGET, MAX_TARGET):
            raise ValueError("Target must be between 12 and 24 °C")
        if key == "minimum" and not bounded(value, 0, 720):
            raise ValueError("Minimum must be between 0 and 720 minutes")
        if key == "away" and value and not self.config.get("residents"):
            raise ValueError(
                "Choose household residents before enabling the away guard"
            )
        if key not in (
            "enabled",
            "target",
            "minimum",
            "overnight",
            "away",
            "allow_unknown",
        ):
            raise ValueError("Unknown setting")
        await self.save(**{key: value})
        self.request()

    def on(self, entity):
        return bool(entity and self.hass.states.is_state(entity, "on"))

    def confirmed_off(self):
        """Distinguish a real tariff end from temporarily unavailable data."""
        cfg = self.config
        if cfg.get("combined") and self.hass.states.is_state(cfg["combined"], "off"):
            return True
        meter_off = self.hass.states.is_state(cfg["meter"], "off")
        free_off = not cfg.get("free") or self.hass.states.is_state(cfg["free"], "off")
        return meter_off and free_off

    def snapshot(self):
        """Read inputs afresh; never rely on an earlier queued event."""
        cfg, d = self.config, self.data
        now = dt_util.now()
        state = self.hass.states.get(cfg["thermostat"])
        a = state.attributes if state else {}
        meter = self.hass.states.get(cfg["meter"])
        # The separately selected real meter or independently confirmed free
        # session must be on. Planned charging and combined helpers alone
        # are insufficient, even if they still have a valid-looking end.
        raw_on = self.on(cfg["meter"])
        free_on = self.on(cfg.get("free"))
        cheap = (raw_on or free_on) and (
            not cfg.get("combined") or self.on(cfg["combined"])
        )
        raw_end = (
            timestamp(meter.attributes.get("current_end")) if raw_on and meter else None
        )
        helper = self.hass.states.get(cfg["end"]) if cfg.get("end") else None
        helper_end = timestamp(helper.state) if cheap and helper else None
        # Prefer the earliest of competing confirmed ends. This conservative
        # choice avoids extending an old raw-meter slot using a stale helper;
        # a genuinely extended slot can re-qualify once its source updates.
        candidates = [t for t in (raw_end, helper_end) if t is not None]
        published = min(candidates) if candidates else None
        remembered = number(d["last_end"]) if d["session"] else None
        self.end = (
            (published if published is not None else remembered) if cheap else None
        )
        remaining = self.end - now.timestamp() if self.end is not None else None
        people = [self.hass.states.get(e) for e in cfg.get("residents", [])]
        away = (
            d["away"]
            and bool(people)
            and all(
                p is not None and p.state not in ("home", "unknown", "unavailable")
                for p in people
            )
        )
        target = number(d["target"])
        blocked = d["manual_block"] or (d["completed"] and published is None)
        snap = Snapshot(
            cheap=cheap,
            remaining=remaining,
            enabled=bool(d["enabled"]),
            owned=bool(d["owned"]),
            blocked=blocked,
            hvac=state.state if state else "unavailable",
            preset=a.get("preset_mode"),
            auto=cfg["auto"],
            boost=cfg["boost"],
            presets=tuple(a.get("preset_modes") or ()),
            actual_target=number(a.get("temperature")),
            schedule=schedule_target(a, now),
            target=target if target is not None else 0,
            minimum=number(d["minimum"]) or 0,
            valid_target=bounded(target, a.get("min_temp"), a.get("max_temp"))
            and self.hass.config.units.temperature_unit == "°C"
            and bounded(d["minimum"], 0, 720),
            allow_unknown=bool(d["allow_unknown"]),
            paused=bool(d["overnight"] and (now.hour >= 22 or now.hour < 3)),
            away=bool(away),
        )
        return snap, published

    @callback
    def start(self):
        """Subscribe to tariff, thermostat and presence changes; tick as backup."""
        if self.unsub:
            return
        self.stopped = False
        cfg = self.config
        deps = {cfg["thermostat"], cfg["meter"], *cfg.get("residents", [])}
        deps.update(cfg[k] for k in ("combined", "free", "end") if cfg.get(k))
        self.unsub = [
            async_track_state_change_event(self.hass, list(deps), self.changed),
            async_track_time_interval(self.hass, self.changed, timedelta(seconds=5)),
        ]
        self.request()

    @callback
    def changed(self, event):
        self.request()

    @callback
    def request(self):
        if self.stopped:
            return
        self.dirty = True
        if self.task is None or self.task.done():
            self.task = self.hass.async_create_task(
                self.run(), name=f"{DOMAIN} reconcile {self.entry.entry_id}"
            )

    async def run(self):
        """Coalesce overlapping callbacks: a single worker owns the commands."""
        async with self.lock:
            while self.dirty and not self.stopped:
                self.dirty = False
                try:
                    await self.reconcile()
                except Exception:
                    self.set_status("command_error_check_thermostat")
                    self.retry_at = self.hass.loop.time() + 10
                    _LOGGER.exception("Ember boost reconciliation failed")

    async def command(self, service, **data):
        """Wait for the service handler, not merely its enqueue acknowledgement."""
        try:
            async with asyncio.timeout(ACK_SECONDS):
                await self.hass.services.async_call(
                    "climate",
                    service,
                    {"entity_id": self.config["thermostat"], **data},
                    blocking=True,
                )
        except TimeoutError:
            # The remote controller may still process a cancelled request.
            # Keep ownership and require another verified handback rather
            # than assuming cancelling the local coroutine undid the command.
            self.uncertain_until = self.hass.loop.time() + ACK_SECONDS
            raise

    def fresh(self, target, preset=None):
        s, _ = self.snapshot()
        return (
            s.eligibility() is None
            and not self.data["returning"]
            and s.owned
            and close(s.target, target)
            and not s.manual
            and (preset is None or s.preset == preset)
        )

    async def wait(self, predicate, abort=None):
        """Allow delayed confirmation, but stop waiting if the tariff changes."""
        end = self.hass.loop.time() + ACK_SECONDS
        while self.hass.loop.time() < end:
            if abort and abort():
                return False
            if predicate():
                return True
            await asyncio.sleep(0.25)
        return False

    async def reconcile(self):
        s, published = self.snapshot()
        # A confirmed off transition ends the session. Remember a previously
        # published cutoff if the end sensor disappears mid-session; missing
        # metadata must not revive a boost we've already handed back.
        if self.confirmed_off():
            await self.save(
                session=False, last_end=None, manual_block=False, completed=False
            )
        elif s.cheap:
            await self.save(
                session=True,
                **({"last_end": published} if published is not None else {}),
            )
        s, _ = self.snapshot()
        if s.owned and s.manual:
            await self.save(
                owned=False, returning=False, manual_block=not self.confirmed_off()
            )
            self.set_status("manual_control")
            return
        if s.owned and (self.data["returning"] or s.eligibility() is not None):
            # Handback wins over any pending raise/renew. Once begun it is
            # completed even if a further extension is announced meanwhile.
            first_return = not self.data["returning"]
            await self.save(returning=True)
            if (
                first_return
                or self.hass.loop.time() >= self.retry_at
                or (self.last_cheap and not s.cheap)
            ):
                await self.handback()
            self.last_cheap = s.cheap
            return
        self.last_cheap = s.cheap
        if self.hass.loop.time() < self.retry_at:
            return
        if not s.owned:
            if not s.can_start:
                self.set_status(s.eligibility() or "normal_schedule_or_manual_target")
                return
            # Persist ownership before touching the thermostat so HA restart
            # cannot lose track of a partially applied setpoint.
            await self.save(owned=True, returning=False)
            s, _ = self.snapshot()
        if s.preset == s.boost and close(s.actual_target, s.target):
            self.set_status("boost_active")
            return
        await self.raise_or_renew(s.target)

    async def raise_or_renew(self, target):
        s, _ = self.snapshot()
        if not self.fresh(target) or s.preset not in (s.auto, s.boost):
            self.dirty = True
            return
        self.set_status("starting_or_renewing")
        # EPH accepts the setpoint in Auto, then transitions to native timed
        # Boost. Changing a running target first exits its existing Boost.
        if s.preset == s.boost:
            await self.command("set_preset_mode", preset_mode=s.auto)
            if not await self.wait(
                lambda: self.snapshot()[0].preset == s.auto,
                lambda: not self.fresh(target),
            ):
                await self.defer()
                return
        if not self.fresh(target, s.auto):
            self.dirty = True
            return
        await self.command("set_temperature", temperature=target)
        if not await self.wait(
            lambda: close(self.snapshot()[0].actual_target, target),
            lambda: not self.fresh(target, s.auto),
        ):
            await self.defer()
            return
        if not self.fresh(target, s.auto):
            self.dirty = True
            return
        await self.command("set_preset_mode", preset_mode=s.boost)
        if not await self.wait(
            lambda: (
                self.snapshot()[0].preset == s.boost
                and close(self.snapshot()[0].actual_target, target)
            ),
            lambda: not self.fresh(target),
        ):
            await self.defer()
            return
        self.set_status("boost_active")

    async def defer(self):
        # If the tariff vanished during a wait, the next loop immediately
        # enters handback, not another raise. Other failures back off.
        s, _ = self.snapshot()
        self.retry_at = self.hass.loop.time() + 10 if s.eligibility() is None else 0
        self.set_status("awaiting_confirmation")
        self.dirty = True

    async def handback(self):
        """Return to native Auto and verify the current scheduled target."""
        s, _ = self.snapshot()
        self.set_status("restoring_schedule")
        if s.manual:
            await self.save(
                owned=False, returning=False, manual_block=not self.confirmed_off()
            )
            self.set_status("manual_control")
            return
        if s.hvac != "heat" or s.auto not in s.presets:
            self.set_status("restore_pending_check_thermostat")
            self.retry_at = self.hass.loop.time() + 10
            return
        # Send Auto even if it already reports Auto: a partial raise may
        # have left a temporary target behind. Never touch boiler hardware.
        await self.command("set_preset_mode", preset_mode=s.auto)
        if not await self.wait(
            lambda: self.snapshot()[0].preset == s.auto or self.snapshot()[0].manual
        ):
            self.set_status("restore_pending_check_thermostat")
            self.retry_at = self.hass.loop.time() + 10
            return
        s, _ = self.snapshot()
        if s.manual:
            await self.save(
                owned=False, returning=False, manual_block=not self.confirmed_off()
            )
            self.set_status("manual_control")
            return
        if s.hvac != "heat" or s.schedule is None or s.preset != s.auto:
            self.set_status("restore_pending_check_thermostat")
            self.retry_at = self.hass.loop.time() + 10
            return
        if not close(s.actual_target, s.schedule):
            await self.command("set_temperature", temperature=s.schedule)
        if not await self.wait(lambda: self.restored() or self.snapshot()[0].manual):
            self.set_status("restore_pending_check_thermostat")
            self.retry_at = self.hass.loop.time() + 10
            return
        if self.hass.loop.time() < self.uncertain_until:
            # A service handler timed out; continue owning the thermostat
            # until the uncertainty interval ends and Auto is checked again.
            self.set_status("restore_pending_check_thermostat")
            self.retry_at = self.uncertain_until
            return
        s, _ = self.snapshot()
        # Clear the persisted marker only on a newly read verified schedule.
        await self.save(
            owned=False,
            returning=False,
            completed=not self.confirmed_off(),
            manual_block=s.manual and not self.confirmed_off(),
        )
        self.retry_at = 0
        self.set_status("manual_control" if s.manual else "schedule_restored")

    def restored(self):
        s, _ = self.snapshot()
        return (
            s.hvac == "heat"
            and s.preset == s.auto
            and s.schedule is not None
            and close(s.actual_target, s.schedule)
        )

    async def prepare_unload(self):
        """Prevent removing a controller with an unresolved heating override."""
        await self.save(enabled=False)
        self.stopped = True
        for unsubscribe in self.unsub:
            unsubscribe()
        self.unsub.clear()
        if self.task is not None:
            await self.task
        async with self.lock:
            if self.data["owned"]:
                try:
                    await self.handback()
                except Exception:
                    _LOGGER.exception("Cannot confirm handback before unload")
                    self.set_status("restore_pending_check_thermostat")
        if self.data["owned"]:
            self.start()
            return False
        return True

    @callback
    def stop_listening(self):
        """Stop commands when HA forcibly removes a config entry."""
        self.stopped = True
        for unsubscribe in self.unsub:
            unsubscribe()
        self.unsub.clear()
