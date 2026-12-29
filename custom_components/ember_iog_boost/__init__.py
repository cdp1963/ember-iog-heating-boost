"""Ember Intelligent Octopus Go heating boost integration."""

from .const import DOMAIN, PLATFORMS
from .controller import Controller


async def async_setup_entry(hass, entry):
    """Restore ownership before any thermostat reconciliation."""
    controller = Controller(hass, entry)
    await controller.restore()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = controller
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    controller.start()
    return True


async def async_unload_entry(hass, entry):
    """Do not silently abandon an owned boost during unload."""
    controller = hass.data[DOMAIN][entry.entry_id]
    if not await controller.prepare_unload():
        return False
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        controller.start()
        return False
    hass.data[DOMAIN].pop(entry.entry_id)
    return True


async def async_remove_entry(hass, entry):
    """HA may remove an entry even when its unload returned False.

    Warn the user explicitly and preserve ownership evidence if that happens.
    A removed integration cannot guarantee continued automatic recovery.
    """
    from homeassistant.components import persistent_notification
    from homeassistant.helpers.storage import Store

    store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
    controller = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    if controller is not None:
        controller.stop_listening()
        if controller.task is not None:
            await controller.task
        owned = controller.data["owned"]
    else:
        persisted = await store.async_load()
        owned = isinstance(persisted, dict) and persisted.get("owned")
    if owned:
        persistent_notification.async_create(
            hass,
            "Ember boost was removed before normal schedule restoration could be confirmed. Check the physical thermostat now and restore its normal programme. Automatic recovery cannot continue after removal.",
            title="Ember heating boost: check thermostat",
            notification_id=f"{DOMAIN}_{entry.entry_id}_removal",
        )
        return
    await store.async_remove()
