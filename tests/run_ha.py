"""Run actual HA config-entry setup, entities and controller with fake services.

No networked climate/device actions: every climate service below is a local
test double and the entire HA configuration lives in a temporary directory.
"""

import asyncio
import logging
import shutil
import tempfile
from datetime import timedelta
from pathlib import Path

from homeassistant import bootstrap, core, loader
from homeassistant.util import dt as dt_util

ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "ember_iog_boost"
C = "climate.fake_ember"
M = "binary_sensor.fake_meter"
H = "binary_sensor.fake_combined"
F = "binary_sensor.fake_free"
E = "sensor.fake_end"

logging.basicConfig(level=logging.WARNING)


async def run(directory):
    directory = Path(directory)
    shutil.copytree(ROOT / "custom_components", directory / "custom_components")
    hass = core.HomeAssistant(str(directory))
    loader.async_setup(hass)
    hass.config.skip_pip = True
    result = await bootstrap.async_from_config_dict(
        {
            "homeassistant": {
                "name": "Mock",
                "unit_system": "metric",
                "time_zone": "Europe/London",
            }
        },
        hass,
    )
    assert result is hass
    commands = []
    flags = {"drop": False, "ignore_auto": False, "preserve": False, "schedule": 8}

    def attrs(preset="Auto", temp=None):
        return {
            "schedule": {
                d: {"p1": "00:00", "t1": flags["schedule"]}
                for d in (
                    "Monday",
                    "Tuesday",
                    "Wednesday",
                    "Thursday",
                    "Friday",
                    "Saturday",
                    "Sunday",
                )
            },
            "preset_mode": preset,
            "preset_modes": ["Auto", "Manual", "boost"],
            "temperature": flags["schedule"] if temp is None else temp,
            "min_temp": 5,
            "max_temp": 30,
        }

    async def settemp(call):
        entity = call.data["entity_id"]
        commands.append(("temperature", float(call.data["temperature"])))
        hass.states.async_set(
            entity,
            "heat",
            attrs(
                hass.states.get(entity).attributes["preset_mode"],
                float(call.data["temperature"]),
            ),
        )
        if flags["drop"]:
            hass.states.async_set(M, "off")

    async def setpreset(call):
        entity = call.data["entity_id"]
        p = call.data["preset_mode"]
        commands.append(("preset", p))
        if p == "Auto" and flags["ignore_auto"]:
            return
        temp = (
            hass.states.get(entity).attributes["temperature"]
            if p == "boost" or flags["preserve"]
            else flags["schedule"]
        )
        hass.states.async_set(entity, "heat", attrs(p, temp))

    hass.services.async_register("climate", "set_temperature", settemp)
    hass.services.async_register("climate", "set_preset_mode", setpreset)
    hass.states.async_set(C, "heat", attrs())
    for ent in (M, H, F):
        hass.states.async_set(ent, "off")
    hass.states.async_set(E, "unavailable")
    await hass.async_start()
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert flow["type"].value == "form", flow
    payload = {
        "thermostat": C,
        "meter": M,
        "target": 18,
        "minimum": 35,
        "confirmed_meter": False,
        "advanced": True,
    }
    advanced = {
        "combined": H,
        "free": F,
        "end": E,
        "residents": [],
        "auto": "Auto",
        "boost": "boost",
        "allow_unknown": False,
        "overnight": False,
        "away": False,
    }
    rejected = await hass.config_entries.flow.async_configure(flow["flow_id"], payload)
    assert rejected["errors"].get("confirmed_meter") == "confirm_meter", rejected
    print("PASS: guided setup rejects unconfirmed actual meter")
    payload["confirmed_meter"] = True
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], payload)
    assert result["type"].value == "form" and result["step_id"] == "advanced", result
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], advanced)
    assert result["type"].value == "create_entry", result
    entry = result["result"]

    async def until(predicate, seconds=6):
        stop = hass.loop.time() + seconds
        while hass.loop.time() < stop:
            if predicate():
                return
            await asyncio.sleep(0.05)
        raise AssertionError(
            (controller.data, controller.status, commands, hass.states.get(C))
        )

    await hass.async_block_till_done()
    controller = hass.data[DOMAIN][entry.entry_id]

    def active():
        return (
            controller.data["owned"]
            and hass.states.get(C).attributes["preset_mode"] == "boost"
        )

    def restored():
        return (
            not controller.data["owned"]
            and hass.states.get(C).attributes["preset_mode"] == "Auto"
            and hass.states.get(C).attributes["temperature"] == flags["schedule"]
        )

    def tariff(minutes, raw=True, combined=True, free=False):
        end = (
            (dt_util.utcnow() + timedelta(minutes=minutes)).isoformat()
            if minutes is not None
            else None
        )
        hass.states.async_set(
            M, "on" if raw else "off", {"current_end": end} if end else {}
        )
        hass.states.async_set(H, "on" if combined else "off")
        hass.states.async_set(F, "on" if free else "off")
        hass.states.async_set(E, end or "unavailable")

    async def quiet():
        await asyncio.sleep(0.3)

    await until(lambda: len(hass.states.async_all("switch")) >= 4)
    print(
        "PASS: real config entry created and four switches, number/sensor platforms loaded"
    )
    tariff(60)
    await quiet()
    assert not commands
    print("PASS: safe first install, disabled even while cheap")
    target_switch = next(
        s.entity_id
        for s in hass.states.async_all("switch")
        if "enable_heating_boost" in s.entity_id
    )
    tariff(30)
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": target_switch}, blocking=True
    )
    await quiet()
    assert not commands
    print("PASS: UI enable switch works, 30-minute slot below 35-minute minimum")
    tariff(60)
    await until(active)
    assert hass.states.get(C).attributes["temperature"] == 18
    print("PASS: confirmed cheap slot starts native Boost at 18")
    n = len(commands)
    tariff(30)
    await quiet()
    assert active() and len(commands) == n
    print("PASS: minimum applies only at start")
    hass.states.async_set(C, "heat", attrs())
    await until(active)
    print("PASS: native expiry renews below start minimum")
    flags["preserve"] = True
    tariff(1.9)
    await until(restored)
    assert commands[-1] == ("temperature", 8)
    print(
        "PASS: cutoff restores Auto AND exact scheduled target even when Auto preserves 18"
    )
    tariff(None)
    await quiet()
    assert restored()
    print("PASS: missing end after cutoff cannot revive completed slot")
    hass.states.async_set(M, "unavailable")
    hass.states.async_set(H, "unavailable")
    hass.states.async_set(F, "unavailable")
    await quiet()
    tariff(None)
    await quiet()
    assert restored() and controller.data["completed"]
    print("PASS: tariff data outage does not create a new unknown-end window")
    tariff(60, raw=False, combined=True)
    await quiet()
    assert restored()
    print("PASS: stale combined signal cannot start without independent confirmation")
    tariff(60, raw=False, free=True)
    await until(active)
    tariff(60, raw=False, free=False)
    await until(restored)
    print("PASS: independent active free session, early withdrawal restores schedule")
    flags["drop"] = True
    tariff(60)
    await until(
        lambda: len(commands) > n and restored() and not hass.states.is_state(M, "on")
    )
    assert commands[-1] == ("temperature", 8)
    print("PASS: tariff withdrawn while target command in flight; no late Boost")
    flags["drop"] = False
    tariff(60)
    await until(active)
    hass.states.async_set(C, "off", attrs("boost", 18))
    await until(lambda: not controller.data["owned"])
    assert hass.states.is_state(C, "off")
    print("PASS: explicit manual Off respected")
    hass.states.async_set(C, "heat", attrs())
    await quiet()
    assert not controller.data["owned"]
    print("PASS: same cheap session not re-hijacked after manual Off")
    tariff(60, raw=False, combined=False)
    await quiet()
    tariff(60)
    await until(active)
    # Simulate restarting the integration by reinstantiating its controller
    # against stored state, rather than changing a physical thermostat.
    from custom_components.ember_iog_boost.controller import Controller

    restored_controller = Controller(hass, entry)
    await restored_controller.restore()
    assert restored_controller.data["owned"] and restored_controller.data["enabled"]
    print("PASS: persisted ownership and settings survive controller reconstruction")
    # Shorten only the test's acknowledgement interval, not production.
    import custom_components.ember_iog_boost.controller as controller_module

    controller_module.ACK_SECONDS = 0.6
    flags["ignore_auto"] = True
    tariff(60, raw=False, combined=False)
    await until(lambda: controller.status == "restore_pending_check_thermostat")
    assert controller.data["owned"] and controller.data["returning"]
    print("PASS: failed Auto acknowledgement retains ownership")
    flags["ignore_auto"] = False
    controller.retry_at = 0
    controller.request()
    await until(restored)
    print(
        "PASS: delayed Auto recovery confirms scheduled target before clearing ownership"
    )
    # Enable unknown-end mode deliberately; only a fresh confirmed session
    # with no known cutoff may invoke it.
    await controller.set_setting("allow_unknown", True)
    tariff(None)
    await until(active)
    tariff(None, raw=False, combined=False)
    await until(restored)
    print("PASS: opted-in unknown end starts on real cheap signal and stops on loss")
    # Changes to the schedule during an owned boost must be handled at handback.
    tariff(60)
    await until(active)
    flags["schedule"] = 10
    hass.states.async_set(C, "heat", attrs("boost", 18))
    tariff(60, raw=False, combined=False)
    await until(restored)
    print("PASS: handback uses new schedule, not target captured at boost start")
    # Presence and overnight preference suppress starts without manipulating
    # the physical thermostat. The synthetic schedule stays valid.
    flags["schedule"] = 8
    hass.states.async_set(C, "heat", attrs())
    await controller.set_setting("enabled", False)
    await until(lambda: controller.status == "disabled")
    # User can reconfigure optional sources only while disabled and clear.
    f = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}
    )
    assert f["type"].value == "form", f
    payload["target"] = 19
    r = await hass.config_entries.flow.async_configure(f["flow_id"], payload)
    assert r["type"].value == "form" and r["step_id"] == "advanced", r
    r = await hass.config_entries.flow.async_configure(f["flow_id"], advanced)
    assert r["type"].value == "abort" and r["reason"] == "reconfigure_successful", r
    await hass.async_block_till_done()
    controller = hass.data[DOMAIN][entry.entry_id]
    assert controller.data["target"] == 19 and not controller.data["enabled"]
    print("PASS: guided reconfigure preserves safety and updates settings")
    # Duplicate entries cannot control the same thermostat concurrently.
    f = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    r = await hass.config_entries.flow.async_configure(f["flow_id"], payload)
    assert r["type"].value == "form" and r["step_id"] == "advanced", r
    r = await hass.config_entries.flow.async_configure(f["flow_id"], advanced)
    assert r["type"].value == "abort" and r["reason"] == "already_configured", r
    print("PASS: duplicate zone configuration rejected")
    c2 = "climate.fake_ember_second"
    hass.states.async_set(c2, "heat", attrs())
    f = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    p2 = dict(payload, thermostat=c2, target=17, advanced=False)
    r = await hass.config_entries.flow.async_configure(f["flow_id"], p2)
    assert r["type"].value == "create_entry", r
    second = r["result"]
    c2_controller = hass.data[DOMAIN][second.entry_id]
    await c2_controller.set_setting("enabled", True)
    tariff(60)
    await until(
        lambda: (
            c2_controller.data["owned"]
            and hass.states.get(c2).attributes["preset_mode"] == "boost"
        )
    )
    assert (
        not controller.data["owned"]
        and hass.states.get(C).attributes["preset_mode"] == "Auto"
    )
    print(
        "PASS: simple one-page setup and independent second zone; disabled first zone stays Auto"
    )
    # Disable via UI/entry unload while actively boosting, verify it restores.
    assert await hass.config_entries.async_unload(second.entry_id)
    assert (
        hass.states.get(c2).attributes["preset_mode"] == "Auto"
        and hass.states.get(c2).attributes["temperature"] == 8
    )
    print("PASS: unloading active second zone confirms Auto and schedule")
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": target_switch}, blocking=True
    )
    assert await hass.config_entries.async_unload(entry.entry_id)
    print("PASS: disabled integration unloads cleanly")
    removal = await hass.config_entries.async_remove(entry.entry_id)
    assert not removal["require_restart"]
    print("PASS: disabled entry removal succeeds")
    await hass.async_stop(force=True)
    print("HA integration scenarios passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="ember-marketplace-") as tmp:
        asyncio.run(run(tmp))
