"""Transparent control status and current confirmed cheap-window end."""

from datetime import UTC, datetime
from typing import ClassVar

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity

from .const import DOMAIN
from .entity import BoostEntity


async def async_setup_entry(hass, entry, async_add_entities):
    c = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([Status(c, "status"), End(c, "end")])


class Status(BoostEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options: ClassVar[list[str]] = [
        "initializing",
        "disabled",
        "not_cheap",
        "manual_or_completed_window",
        "paused_or_away",
        "thermostat_unavailable_or_unsupported",
        "invalid_schedule_or_settings",
        "unknown_end",
        "cutoff",
        "short_window",
        "manual_control",
        "normal_schedule_or_manual_target",
        "starting_or_renewing",
        "boost_active",
        "awaiting_confirmation",
        "restoring_schedule",
        "restore_pending_check_thermostat",
        "schedule_restored",
        "command_error_check_thermostat",
        "schedule_already_warmer",
    ]

    @property
    def native_value(self):
        return self.controller.status


class End(BoostEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self):
        value = self.controller.end
        return datetime.fromtimestamp(value, UTC) if value is not None else None
