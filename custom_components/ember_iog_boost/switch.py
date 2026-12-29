"""User-owned switches; only enable explicitly after a supervised check."""

from homeassistant.components.switch import SwitchEntity

from .const import DOMAIN
from .entity import BoostEntity


async def async_setup_entry(hass, entry, async_add_entities):
    c = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [Setting(c, k) for k in ("enabled", "overnight", "away", "allow_unknown")]
    )


class Setting(BoostEntity, SwitchEntity):
    @property
    def is_on(self):
        return bool(self.controller.data[self.key])

    async def async_turn_on(self, **kwargs):
        await self.controller.set_setting(self.key, True)

    async def async_turn_off(self, **kwargs):
        await self.controller.set_setting(self.key, False)
