"""Support diagnostics omit household identifiers, entity IDs and schedules."""


async def async_get_config_entry_diagnostics(hass, entry):
    from .const import DOMAIN

    c = hass.data[DOMAIN][entry.entry_id]
    snap, _ = c.snapshot()
    return {
        "status": c.status,
        "owned": snap.owned,
        "returning": c.data["returning"],
        "confirmed_cheap": snap.cheap,
        "end_known": snap.remaining is not None,
        "eligible": snap.eligibility() is None,
        "ineligible_reason": snap.eligibility(),
        "schedule_valid": snap.schedule is not None,
        "configuration": {
            "combined_signal": bool(entry.data.get("combined")),
            "free_confirmation": bool(entry.data.get("free")),
            "end_sensor": bool(entry.data.get("end")),
            "presence_guard": bool(c.data["away"]),
            "overnight_pause": bool(c.data["overnight"]),
            "unknown_end_allowed": bool(c.data["allow_unknown"]),
        },
    }
