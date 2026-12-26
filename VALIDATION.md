# Validation for v0.1.0

Performed in an isolated Home Assistant Core **2025.12.5** environment, Python 3.13, with synthetic tariff states and locally registered mock climate services. No communication with a real thermostat, boiler, Octopus account or car occurred.

- Core `hass --script check_config` accepted a configuration that instantiates the blueprint with fake entities and helpers.
- Actual Home Assistant automation execution passed:
  1. A 30-minute slot does not start with a 35-minute minimum.
  2. A 40-minute slot starts.
  3. The active boost continues with 30 minutes left.
  4. The active boost continues with 3 minutes left.
  5. Auto is restored at the two-minute cutoff.
  6. It does not restart below the selected minimum.
  7. Early loss of cheap eligibility restores Auto.
  8. Unknown end time restores Auto.
  9. Disabling the boost restores Auto.
  10. A manually switched-off thermostat stays off.
- Offline YAML/input structure checks and 14 decision-boundary/guard cases passed.
- HTTP/frontend components could not start in the isolated runner because its network-interface access was restricted. The automation engine and input helpers ran successfully. The visual dashboard has not been rendered in a separate live HA UI.
- These results do not certify tariff data, physical controller response, or electrical safety. See the README for supervised testing and rollback before enabling.

## Reproduce

In a Python 3.13 virtual environment with `homeassistant==2025.12.5` and its dependencies:

```sh
python -m unittest test_preview -v
python run_core_scenarios.py
```

The latter uses a freshly created temporary HA configuration and mocks climate service calls instead of connecting to any physical devices. It should never be pointed at an existing installation.

For an independent configuration check, copy the fixture to a new test directory as `configuration.yaml`, put the blueprint in `blueprints/automation/ember/ember_iog_boost.yaml`, and run `hass -c <that-new-directory> --script check_config`.
