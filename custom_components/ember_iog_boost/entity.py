"""Shared device and entity IDs; controls belong to a single climate zone."""

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN


class BoostEntity(Entity):
    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, controller, key):
        self.controller, self.key = controller, key
        entry = controller.entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"Ember boost – {entry.title}",
            manufacturer="Community integration",
            model="Intelligent Octopus Go Heating Boost",
        )

    async def async_added_to_hass(self):
        self.controller.listeners.add(self.async_write_ha_state)
        self.async_on_remove(
            lambda: self.controller.listeners.discard(self.async_write_ha_state)
        )
