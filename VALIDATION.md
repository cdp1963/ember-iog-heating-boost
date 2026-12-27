# Validation for v0.1.1

## Field observation informing the change

On 27 December 2026, the previous temporary setpoint in Auto repeatedly reverted. A native timed Boost held its target; the first one-hour renewal occurred at 15:06, the normal schedule was restored at 15:58, and the cheap-rate window ended at 16:00. These observations were on one installation of Home Assistant and the EPH Ember integration, not an independent deployment of this portable blueprint. No identifying household data or private configuration is included.

## Portable release tests

Executed in isolated Home Assistant Core **2025.12.5**, Python 3.13, with synthetic tariff states and registered mock climate services. No communication with a thermostat, boiler, Octopus account or car occurred.

- `hass --script check_config` passed with the fixture instantiating the revised blueprint.
- Offline YAML/input structure checks and 19 timing/guard decision cases passed.
- Actual automation-engine tests passed 23 scenarios across the default and strict configurations:
  - Known short versus long windows; native Boost at the target; no repeated command below starting minimum; simulated native expiry/renewal; three minutes remaining; two-minute cutoff; no below-minimum restart.
  - Unexpected tariff loss; native meter fallback respects minimum, starts and cuts off; disappearance of the end after cutoff does not restart the same unknown-end window.
  - Confirmed cheap electricity with a genuinely unknown end starts; loss of eligibility restores Auto; expired known end is not treated as unknown.
  - Disabling the boost restores Auto; changing the target re-enters native Boost; manual Off stays Off; manual preset is not hijacked; loss of cheap eligibility during the target command prevents starting native Boost.
  - Strict unknown-end option blocks a new unknown window; separate native meter supplies fallback for a combined cheap signal; strict mode restores Auto on loss of known end.

The HTTP/frontend components of the isolated environment could not start because its network-interface access was restricted. The automation engine and input helper services ran successfully. The example dashboard YAML parses; it has not been rendered in an independent live HA UI. The tests do not establish actual billing eligibility, audible/physical controller behaviour or electrical safety. Simulated expiry changes the reported preset; it does not wait a real hour. Test your own installation under supervision.

## Reproduce

In a Python 3.13 virtual environment with `homeassistant==2025.12.5` and its dependencies:

```sh
python -m unittest test_preview -v
python run_core_scenarios.py
python run_core_scenarios.py --strict
```

These scripts create temporary HA configurations and mock climate service calls. Never point them at an existing installation.

For an independent configuration check, copy the fixture to a new test directory as `configuration.yaml`, put the blueprint in `blueprints/automation/ember/ember_iog_boost.yaml`, then run `hass -c <that-new-directory> --script check_config`. The v0.1.0 test evidence remains in the repository's v0.1.0 tag.
