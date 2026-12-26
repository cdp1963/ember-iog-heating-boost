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

async def run(config_dir):
    hass=core.HomeAssistant(str(config_dir))
    loader.async_setup(hass)
    hass.config.skip_pip=True
    with (config_dir / "configuration.yaml").open() as f: config=yaml.safe_load(f)
    config.pop("template")
    result=await bootstrap.async_from_config_dict(config,hass)
    assert result is hass
    commands=[]
    def climate_attrs(preset="Auto", temp=15):
        return {"preset_modes":["Auto","Manual"],"preset_mode":preset,"temperature":temp,"min_temp":5,"max_temp":30,"temperature_unit":"°C"}
    async def settemp(call):
        commands.append(("temperature",float(call.data["temperature"])))
        hass.states.async_set(C,"heat",climate_attrs("Manual",float(call.data["temperature"])))
    async def setpreset(call):
        commands.append(("preset",call.data["preset_mode"]))
        hass.states.async_set(C,"heat",climate_attrs(call.data["preset_mode"],15))
    hass.services.async_register("climate","set_temperature",settemp)
    hass.services.async_register("climate","set_preset_mode",setpreset)
    hass.states.async_set(C,"heat",climate_attrs())
    hass.states.async_set(CHEAP,"off")
    hass.states.async_set(END,"unavailable",{"device_class":"timestamp"})
    await hass.async_start()
    await hass.async_block_till_done()
    assert hass.states.get(A) is not None, [s.entity_id for s in hass.states.async_all("automation")]
    async def settle():
        await hass.async_block_till_done()
    async def helper(entity,on):
        await hass.services.async_call("input_boolean","turn_on" if on else "turn_off",{"entity_id":entity},blocking=True)
        await settle()
    async def end(minutes):
        hass.states.async_set(END,(dt_util.utcnow()+dt.timedelta(minutes=minutes)).isoformat(),{"device_class":"timestamp"})
        await settle()
    async def cheap(on):
        hass.states.async_set(CHEAP,"on" if on else "off")
        await settle()
    def expect(active, preset):
        assert hass.states.is_state(ACTIVE, "on" if active else "off"), (hass.states.get(ACTIVE),commands)
        assert hass.states.get(C).attributes["preset_mode"] == preset, (hass.states.get(C),commands)
    await helper("input_boolean.boost_enabled", True)
    await end(30); await cheap(True); expect(False,"Auto"); print("PASS: short slot does not start")
    await end(40); expect(True,"Manual"); print("PASS: 40-minute slot starts")
    await end(30); expect(True,"Manual"); print("PASS: continues with 30 minutes")
    await end(3); expect(True,"Manual"); print("PASS: continues with 3 minutes")
    await end(1.98); expect(False,"Auto"); print("PASS: restores Auto at two-minute cutoff")
    await end(30); expect(False,"Auto"); print("PASS: does not restart below minimum")
    await end(40); expect(True,"Manual")
    await cheap(False); expect(False,"Auto"); print("PASS: unexpected tariff loss restores Auto")
    await cheap(True); expect(True,"Manual")
    hass.states.async_set(END,"unavailable",{"device_class":"timestamp"}); await settle()
    expect(False,"Auto"); print("PASS: unknown end restores Auto")
    await end(40); expect(True,"Manual")
    await helper("input_boolean.boost_enabled", False); expect(False,"Auto"); print("PASS: turning boost off restores Auto")
    await helper("input_boolean.boost_enabled",True); expect(True,"Manual")
    hass.states.async_set(C,"off",climate_attrs("Manual",18)); await cheap(False); expect(False,"Manual"); assert hass.states.is_state(C,"off"); print("PASS: off thermostat stays off")
    print("PASS: all isolated HA automation scenarios; simulated climate services only")
    await hass.async_stop(force=True)
if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="ember-ha-test-") as td:
        config_dir = Path(td)
        target = config_dir / "blueprints/automation/ember"
        target.mkdir(parents=True)
        shutil.copy(ROOT / "ember_iog_boost.yaml", target)
        shutil.copy(ROOT / "fixture.yaml", config_dir / "configuration.yaml")
        asyncio.run(run(config_dir))
