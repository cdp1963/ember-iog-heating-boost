import asyncio, datetime as dt, logging, shutil, tempfile, yaml
from pathlib import Path
from homeassistant import bootstrap, core, loader
from homeassistant.const import STATE_ON, STATE_OFF
from homeassistant.util import dt as dt_util

logging.basicConfig(level=logging.WARNING)
ROOT = Path(__file__).resolve().parent
A="automation.test_ember_boost"
C="climate.fake_ember"
CHEAP="binary_sensor.test_cheap"
END="sensor.test_end"
ACTIVE="input_boolean.boost_active"

async def run(config_dir, strict=False):
    hass=core.HomeAssistant(str(config_dir))
    loader.async_setup(hass)
    hass.config.skip_pip=True
    with (config_dir / "configuration.yaml").open() as f: config=yaml.safe_load(f)
    config.pop("template")
    if strict:
        config["automation"][0]["use_blueprint"]["input"].update(
            allow_unknown_end=False, native_offpeak="binary_sensor.test_native_meter", confirmed_free="binary_sensor.test_free")
    result=await bootstrap.async_from_config_dict(config,hass)
    assert result is hass
    commands=[]
    drop_during_target=False
    ignore_auto=False
    preserve_target_on_auto=False
    schedule_target=15
    shorten_on_auto=False
    def climate_attrs(preset="Auto", temp=15):
        return {"schedule": {d: {"p1": "00:00", "t1": schedule_target} for d in ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]}, "preset_modes":["Auto","Manual","boost"],"preset_mode":preset,"temperature":temp,"min_temp":5,"max_temp":30,"temperature_unit":"°C"}
    async def settemp(call):
        commands.append(("temperature",float(call.data["temperature"])))
        hass.states.async_set(C,"heat",climate_attrs(hass.states.get(C).attributes["preset_mode"],float(call.data["temperature"])))
        if drop_during_target:
            hass.states.async_set(CHEAP, "off")
    async def setpreset(call):
        commands.append(("preset",call.data["preset_mode"]))
        preset = call.data["preset_mode"]
        if preset == "Auto" and ignore_auto:
            return
        temp = hass.states.get(C).attributes["temperature"] if preset == "boost" or preserve_target_on_auto else schedule_target
        hass.states.async_set(C,"heat",climate_attrs(preset,temp))
        if preset == "Auto" and shorten_on_auto:
            hass.states.async_set(END,(dt_util.utcnow()+dt.timedelta(seconds=60)).isoformat(),{"device_class":"timestamp"})
    hass.services.async_register("climate","set_temperature",settemp)
    hass.services.async_register("climate","set_preset_mode",setpreset)
    hass.states.async_set(C,"heat",climate_attrs())
    hass.states.async_set(CHEAP,"off")
    hass.states.async_set(END,"unavailable",{"device_class":"timestamp"})
    await hass.async_start()
    await hass.async_block_till_done()
    assert hass.states.get(A) is not None, [s.entity_id for s in hass.states.async_all("automation")]
    async def settle():
        for _ in range(3):
            await hass.async_block_till_done()
            await asyncio.sleep(0)
    async def helper(entity,on):
        await hass.services.async_call("input_boolean","turn_on" if on else "turn_off",{"entity_id":entity},blocking=True)
        await settle()
    async def end(minutes):
        hass.states.async_set(END,(dt_util.utcnow()+dt.timedelta(minutes=minutes)).isoformat(),{"device_class":"timestamp"})
        await settle()
    async def cheap(on, native_end=None):
        attrs = {} if native_end is None else {"current_end": (dt_util.utcnow()+dt.timedelta(minutes=native_end)).isoformat()}
        hass.states.async_set(CHEAP,"on" if on else "off",attrs)
        await settle()
    def expect(active, preset):
        assert hass.states.is_state(ACTIVE, "on" if active else "off"), (hass.states.get(ACTIVE),commands)
        assert hass.states.get(C).attributes["preset_mode"] == preset, (hass.states.get(C),commands)
    async def no_end():
        hass.states.async_set(END,"unavailable",{"device_class":"timestamp"})
        await settle()
    async def expire_native():
        hass.states.async_set(C,"heat",climate_attrs("Auto",8))
        await settle()
    await helper("input_boolean.boost_enabled", True)
    if strict:
        await cheap(True); expect(False,"Auto"); print("PASS: strict unknown-end policy does not start")
        hass.states.async_set("binary_sensor.test_native_meter","on",{"current_end":(dt_util.utcnow()+dt.timedelta(minutes=40)).isoformat()})
        await settle()
        # A periodic/helper reevaluation incorporates the separate native meter.
        await end(-5); expect(True,"boost"); print("PASS: separate native-meter fallback for combined cheap helper")
        hass.states.async_set("binary_sensor.test_native_meter","off")
        await settle(); expect(False,"Auto"); print("PASS: loss of raw meter confirmation triggers restoration")
        await end(40); expect(False,"Auto"); print("PASS: stale combined signal cannot start with raw meter off")
        hass.states.async_set("binary_sensor.test_free","on")
        await settle(); expect(True,"boost"); print("PASS: independent active free-session confirms combined signal")
        hass.states.async_set("binary_sensor.test_free","off")
        await settle(); expect(False,"Auto"); print("PASS: free-session loss restores Auto immediately")
        await no_end(); expect(False,"Auto"); print("PASS: strict option stays Auto when end becomes unknown")
        await hass.async_stop(force=True)
        return
    await end(30); await cheap(True); expect(False,"Auto"); print("PASS: short slot does not start")
    await end(40); expect(True,"boost"); assert hass.states.get(C).attributes["temperature"]==18; print("PASS: native Boost starts at target")
    count=len(commands); await end(30); expect(True,"boost"); assert len(commands)==count; print("PASS: continues below minimum without resetting native Boost")
    await expire_native(); expect(True,"boost"); assert hass.states.get(C).attributes["temperature"]==18; print("PASS: expiry triggers native renewal below start minimum")
    await end(3); expect(True,"boost"); print("PASS: continues with 3 minutes")
    await end(1.98); expect(False,"Auto"); print("PASS: restores Auto at two-minute cutoff")
    await end(30); expect(False,"Auto"); print("PASS: does not restart below minimum")
    await end(40); expect(True,"boost")
    await cheap(False); expect(False,"Auto"); print("PASS: unexpected tariff loss restores Auto")
    await no_end(); await cheap(True,30); expect(False,"Auto"); print("PASS: native meter fallback respects start minimum")
    await cheap(True,50); expect(True,"boost"); print("PASS: native meter fallback starts with sufficient time")
    await cheap(True,1); expect(False,"Auto"); print("PASS: native meter fallback applies cutoff")
    await cheap(True); expect(False,"Auto"); print("PASS: disappearing end after cutoff cannot restart the same unknown-end window")
    await cheap(False); await cheap(True); expect(True,"boost"); print("PASS: genuinely unknown end with confirmed cheap signal starts")
    await cheap(False); expect(False,"Auto"); print("PASS: unknown-end boost ends on confirmed tariff loss")
    await end(-1); await cheap(True); expect(False,"Auto"); print("PASS: expired known end is not treated as unknown")
    await end(40); expect(True,"boost")
    await helper("input_boolean.boost_enabled", False); expect(False,"Auto"); print("PASS: turning boost off restores Auto")
    await helper("input_boolean.boost_enabled",True); expect(True,"boost")
    await hass.services.async_call("input_number","set_value",{"entity_id":"input_number.target","value":19},blocking=True); await settle()
    expect(True,"boost"); assert hass.states.get(C).attributes["temperature"]==19; print("PASS: changed target re-enters native Boost")
    hass.states.async_set(C,"off",climate_attrs("boost",19)); await settle(); expect(False,"boost"); assert hass.states.is_state(C,"off"); print("PASS: manually switched-off thermostat stays off")
    hass.states.async_set(C,"heat",climate_attrs("Manual",19)); await settle(); expect(False,"Manual"); print("PASS: manual preset is not hijacked")
    await cheap(False)
    hass.states.async_set(C,"heat",climate_attrs())
    await settle()
    drop_during_target=True
    before=len(commands); await cheap(True); expect(False,"Auto")
    assert ("preset","boost") not in commands[before:], commands[before:]
    print("PASS: cheap loss during target command blocks native Boost and restores Auto")
    drop_during_target=False
    await end(40); await cheap(True); expect(True,"boost")
    # Auto mode acknowledgement alone is insufficient: simulate a thermostat
    # retaining the boost target, then deliberately change its timetable.
    preserve_target_on_auto=True
    schedule_target=13
    hass.states.async_set(C,"heat",climate_attrs("boost",18))
    await settle()
    await cheap(False); expect(False,"Auto")
    assert hass.states.get(C).attributes["temperature"]==13, commands
    print("PASS: restores current schedule target before clearing marker")
    preserve_target_on_auto=False
    await end(40); await cheap(True); expect(True,"boost")
    shorten_on_auto=True
    before=len(commands)
    await hass.services.async_call("input_number","set_value",{"entity_id":"input_number.target","value":20},blocking=True)
    await settle(); expect(False,"Auto")
    assert ("temperature",20.0) not in commands[before:],commands[before:]
    print("PASS: cutoff during Auto wait prevents stale target command")
    shorten_on_auto=False
    await cheap(False); await end(40); await cheap(True); expect(True,"boost")
    ignore_auto=True
    await cheap(False)
    assert hass.states.is_state(ACTIVE,"on"), commands
    await asyncio.sleep(20.5)
    assert hass.states.is_state(ACTIVE,"on"), commands
    ignore_auto=False
    # The late acknowledgement must trigger recovery and release ownership.
    hass.states.async_set(C,"heat",climate_attrs("Auto",schedule_target))
    await settle(); expect(False,"Auto")
    print("PASS: delayed Auto acknowledgement retains marker and recovers")
    print("PASS: all isolated HA automation scenarios; simulated climate services only")
    await hass.async_stop(force=True)
if __name__ == "__main__":
    import sys
    with tempfile.TemporaryDirectory(prefix="ember-ha-test-") as td:
        config_dir = Path(td)
        target = config_dir / "blueprints/automation/ember"
        target.mkdir(parents=True)
        shutil.copy(ROOT / "ember_iog_boost.yaml", target)
        shutil.copy(ROOT / "fixture.yaml", config_dir / "configuration.yaml")
        asyncio.run(run(config_dir, strict="--strict" in sys.argv))
