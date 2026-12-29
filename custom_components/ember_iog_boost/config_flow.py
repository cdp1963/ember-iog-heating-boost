"""Guided configuration. Typical users select only thermostat and meter.

Optional free-period, presence and preset configuration lives on the
advanced screen. Each zone can be configured only once.
"""

from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector
from homeassistant.util import dt as dt_util

from .const import DEFAULT_MINIMUM, DEFAULT_TARGET, DOMAIN
from .policy import bounded, schedule_target

DEFAULTS = {
    "auto": "Auto",
    "boost": "boost",
    "target": DEFAULT_TARGET,
    "minimum": DEFAULT_MINIMUM,
    "allow_unknown": False,
    "overnight": False,
    "away": False,
}
RUNTIME_KEYS = ("target", "minimum", "overnight", "away", "allow_unknown")


def entity(domain, multiple=False):
    return selector.EntitySelector(
        selector.EntitySelectorConfig(domain=domain, multiple=multiple)
    )


def basic_schema():
    """No entity IDs to type; actual meter and climate use entity pickers."""
    return vol.Schema(
        {
            vol.Required("thermostat"): entity("climate"),
            vol.Required("meter"): entity("binary_sensor"),
            vol.Required("target", default=DEFAULT_TARGET): vol.All(
                vol.Coerce(float), vol.Range(min=12, max=24)
            ),
            vol.Required("minimum", default=DEFAULT_MINIMUM): vol.All(
                vol.Coerce(int), vol.Range(min=0, max=720)
            ),
            vol.Required("confirmed_meter", default=False): bool,
            vol.Required("advanced", default=False): bool,
        }
    )


def advanced_schema():
    return vol.Schema(
        {
            vol.Optional("combined"): entity("binary_sensor"),
            vol.Optional("free"): entity("binary_sensor"),
            vol.Optional("end"): entity("sensor"),
            vol.Optional("residents"): entity("person", True),
            vol.Required("auto", default="Auto"): str,
            vol.Required("boost", default="boost"): str,
            vol.Required("allow_unknown", default=False): bool,
            vol.Required("overnight", default=False): bool,
            vol.Required("away", default=False): bool,
        }
    )


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Validate selections without sending any thermostat commands."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        return await self.basic(user_input)

    async def async_step_reconfigure(self, user_input=None):
        """Require confirmed handback before changing source selections."""
        entry = self._get_reconfigure_entry()
        controller = self.hass.data.get(DOMAIN, {}).get(entry.entry_id)
        if controller is None or controller.data["enabled"] or controller.data["owned"]:
            return self.async_abort(reason="disable_first")
        return await self.basic(user_input, entry, controller)

    async def basic(self, user_input, entry=None, controller=None):
        errors = {}
        step = "reconfigure" if entry else "user"
        defaults = dict(entry.data) if entry else {}
        if controller:
            defaults.update({k: controller.data[k] for k in RUNTIME_KEYS})
            defaults["advanced"] = True
        if user_input is not None:
            defaults.update(user_input)
            if entry and user_input["thermostat"] != entry.data["thermostat"]:
                errors["thermostat"] = "different_zone"
            if not self.hass.states.get(user_input["thermostat"]):
                errors["thermostat"] = "missing_entity"
            if not self.hass.states.get(user_input["meter"]):
                errors["meter"] = "missing_entity"
            if not user_input["confirmed_meter"]:
                errors["confirmed_meter"] = "confirm_meter"
            if not errors:
                # Auto-detect the exact case offered by Ember for the simple
                # workflow; advanced users can override if their integration
                # reports different preset labels.
                climate = self.hass.states.get(user_input["thermostat"])
                presets = climate.attributes.get("preset_modes") or []
                data = {
                    **DEFAULTS,
                    **{k: v for k, v in user_input.items() if k != "advanced"},
                }
                for label in ("auto", "boost"):
                    match = next(
                        (
                            p
                            for p in presets
                            if isinstance(p, str) and p.casefold() == label
                        ),
                        None,
                    )
                    if match:
                        data[label] = match
                self.pending = data
                self.pending_entry = entry
                self.pending_controller = controller
                self.advanced_defaults = defaults if entry else data
                if user_input["advanced"]:
                    return await self.async_step_advanced()
                errors = self.validate(data)
                if not errors:
                    return await self.finish(data)
        return self.async_show_form(
            step_id=step,
            data_schema=self.add_suggested_values_to_schema(basic_schema(), defaults),
            errors=errors,
        )

    async def async_step_advanced(self, user_input=None):
        errors = {}
        defaults = self.advanced_defaults
        if user_input is not None:
            defaults = {**defaults, **user_input}
            data = {**self.pending, **user_input}
            errors = self.validate(data)
            if not errors:
                return await self.finish(data)
            # Thermostat or meter can have become unavailable while the
            # advanced form was open. A base error explains what to revisit.
            if "thermostat" in errors or "meter" in errors:
                errors["base"] = errors.pop(
                    "thermostat", errors.get("meter", "missing_entity")
                )
                errors.pop("meter", None)
        return self.async_show_form(
            step_id="advanced",
            data_schema=self.add_suggested_values_to_schema(
                advanced_schema(), defaults
            ),
            errors=errors,
        )

    def validate(self, data):
        errors = {}
        climate = self.hass.states.get(data["thermostat"])
        if climate is None:
            errors["thermostat"] = "missing_entity"
        else:
            a = climate.attributes
            if (
                data["auto"] == data["boost"]
                or any(
                    p not in (a.get("preset_modes") or [])
                    for p in (data["auto"], data["boost"])
                )
                or self.hass.config.units.temperature_unit != "°C"
                or schedule_target(a, dt_util.now()) is None
                or not bounded(data["target"], a.get("min_temp"), a.get("max_temp"))
            ):
                errors["thermostat"] = "unsupported"
        for key in ("meter", "combined", "free", "end"):
            if data.get(key) and self.hass.states.get(data[key]) is None:
                errors[key] = "missing_entity"
        if data.get("free") and (
            not data.get("combined")
            or data["free"] in (data["meter"], data["combined"])
        ):
            errors["free"] = "independent_free"
        if data["away"] and not data.get("residents"):
            errors["residents"] = "select_residents"
        return errors

    async def finish(self, data):
        entry = self.pending_entry
        if entry:
            controller = self.pending_controller
            if controller.data["enabled"] or controller.data["owned"]:
                return self.async_abort(reason="disable_first")
            # New sources define a new session. Do not copy old cutoff memory.
            await controller.save(
                enabled=False,
                session=False,
                last_end=None,
                completed=False,
                manual_block=False,
                **{k: data[k] for k in RUNTIME_KEYS},
            )
            return self.async_update_reload_and_abort(entry, data=data)
        await self.async_set_unique_id(data["thermostat"])
        self._abort_if_unique_id_configured()
        climate = self.hass.states.get(data["thermostat"])
        # Disabled until review and a supervised cheap-period test.
        return self.async_create_entry(title=climate.name, data=data)
