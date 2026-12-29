# Validation for v0.1.2 release candidate — 29 December 2026

## Live field observation (maintainer installation; not the portable candidate)
- The 28 December overnight pause sent Auto at 22:00. A delayed acknowledgement caused the first confirmation to time out; the 22:02 retry confirmed Auto at the scheduled temperature before releasing ownership.
- The 29 December tariff cutoff sent Auto at 05:28. The first 20-second confirmation timed out; the tariff-end event at 05:30 reran the handback, both waits completed, and ownership cleared at 05:30:06. The boiler was already idle from 05:04. The observation validates recovery at the tariff end, not guaranteed two-minute advance confirmation or the portable candidate's independent deployments.
- The physical schedule schema (weekday names, `p1..p6` times and `t1..t6` targets) was verified read-only. No personal schedule data, account identifiers or credentials are included in the package.

## Portable candidate tests
In an isolated HA Core 2025.12.5 environment, Python 3.13.18:
- `hass --script check_config` returned success.
- Offline input/YAML structure and the 19 existing decision/guard cases passed.
- The real Home Assistant automation engine passed the original default/strict scenario suite plus new tests for restoration of a changed scheduled target when Auto preserves a stale boosted setpoint, a cutoff while waiting for Auto preventing a subsequent target write, delayed Auto acknowledgement retaining and subsequently releasing ownership, loss of raw tariff confirmation, stale combined helper, and independently confirmed free-session start/end. 30 printed scenario pass labels across final default and strict runs (excluding the overall pass banner).
- The simulated climate service and mock tariff states were not connected to a thermostat, vehicle, boiler or Octopus. The Home Assistant HTTP/frontend and dependent integrations logged setup errors in the restricted isolated environment; the automation engine and helpers ran and passed. The import badge and guided setup have not been clicked on a separate live install. The integration Marketplace edition is a separate project, not included here.
- The 2-minute lead-time is a request; native thermostat acknowledgement can take longer. The ownership marker remains on until the confirmations complete or a deliberate manual mode is selected. Actual billing depends on the tariff source and its freshness.

Reproduce with the commands below (same Python/Core version) using the v0.1.2 files. Preserve old version tags for rollback.

---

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
