"""Read-only indication of outstanding integration-owned thermostat control."""

from homeassistant.components.binary_sensor import BinarySensorEntity

from .const import DOMAIN
from .entity import BoostEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Owned(hass.data[DOMAIN][entry.entry_id], "owned")])


class Owned(BoostEntity, BinarySensorEntity):
    @property
    def is_on(self):
        # Includes a partially applied boost or pending handback. The status
        # sensor distinguishes these from confirmed native Boost.
        return bool(self.controller.data["owned"])
