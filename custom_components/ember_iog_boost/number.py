"""Simple UI controls replacing the setup's former input_number helpers."""

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import UnitOfTemperature, UnitOfTime

from .const import DOMAIN
from .entity import BoostEntity


async def async_setup_entry(hass, entry, async_add_entities):
    c = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            Setting(c, "target", 12, 24, 0.5, UnitOfTemperature.CELSIUS),
            Setting(c, "minimum", 0, 720, 1, UnitOfTime.MINUTES),
        ]
    )


class Setting(BoostEntity, NumberEntity):
    _attr_mode = NumberMode.BOX

    def __init__(self, c, key, low, high, step, unit):
        super().__init__(c, key)
        self._attr_native_min_value = low
        self._attr_native_max_value = high
        self._attr_native_step = step
        self._attr_native_unit_of_measurement = unit

    @property
    def native_value(self):
        return self.controller.data[self.key]

    async def async_set_native_value(self, value):
        await self.controller.set_setting(self.key, value)
