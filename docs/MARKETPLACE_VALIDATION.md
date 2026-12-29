# Marketplace development candidate v0.2.0b1

## What has been tested

This document records pre-publication validation of the beta source. No catalogue submission has been made. There have been no modifications to a real Home Assistant system by this build.

- Home Assistant Core 2025.12.5 (Python 3.13) and 2026.12.0 (Python 3.14). All 26 scenario assertions passed on both. The test loads the integration from its actual custom-components directory using HA's config-entry flow and entity platforms. Climate commands go exclusively to local mocked services.
- Pure policy tests cover the start minimum, cutoff boundary, loss of tariff confirmation, explicit unknown-end opt-in, away/night/disabled/manual guards, unsupported thermostat state, no override of a pre-existing manual target, and EPH schedule resolution across midnight.
- HA scenarios cover form validation, first install disabled, enable switch, native Boost and its renewal, short slots, exact schedule handback when Auto alone preserves the boost temperature, missing end after cutoff, independent free confirmation, early tariff loss, tariff loss between setpoint and native Boost commands, manual Off, persistent ownership reconstruction, delayed acknowledgement/retry, changing schedules, reconfigure, duplicate zone rejection, independent zones and safe unload.
- The legacy blueprint remains a separately tested alternative. Its v0.1.2 isolated automation and live observations are in [VALIDATION.md](../VALIDATION.md).
- All source, brand images, translations, manifest, install links and CI configuration are packaged without household entity IDs or credentials. The actual Core 2026.12 Marketplace installed-content checks passed: loadable manifest version, domain, no built-in collision, Git ref and repository metadata. Ruff formatting/lint checks passed.

## How to reproduce

In a clean Python 3.13 environment:

```bash
pip install 'homeassistant==2025.12.5' pyyaml colorlog
python -m unittest discover -s tests -p 'test_*.py' -v
PYTHONPATH=. python -u tests/run_ha.py
python -m unittest test_preview -v
```

Repeat with Python 3.14 and homeassistant==2026.12.0, and run PYTHONPATH=. python tests/check_marketplace.py for the current installer's local validation. The HA test uses a temporary configuration and mocks the thermostat services. It does not prove soundness against every physical Ember controller or Octopus account. In this sandbox, Home Assistant's HTTP/frontend dependency setup was restricted; the config flow was tested through HA's real flow manager, not by clicking an actual browser UI. Marketplace installation itself was not tested because the candidate is unpublished.

## Before release

1. Review the files and keep the existing published blueprint available. Choose whether to publish a clearly marked beta release, preserving earlier tags.
2. Verify the repository has a public description, relevant topics, Issues enabled and the existing MIT license. Run GitHub's Marketplace validation and hassfest jobs and resolve all findings without ignoring checks. The actions are included but have not run against this unpublished repository state.
3. Install the beta on a disposable/current Home Assistant system through the direct Marketplace install button; confirm integration setup, translations, entity controls, optional advanced settings, and uninstall/rollback.
4. If installing on a real heating zone, obtain approval, back up HA, turn off and verify the previous blueprint's handback, and leave the new integration disabled until a supervised eligible window. Confirm the actual physical thermostat, native renewal, unexpected tariff loss, scheduled temperature restoration, disable and rollback. Do not use fake live cheap signals or run two controllers.
5. Once tested and explicitly approved, publish a stable release with a matching manifest version and Git tag; update the README's candidate notice. Apply to the official Marketplace catalogue using its documented process after validation (fork hacs/default, add cdp1963/ember-iog-heating-boost in alphabetic order to its integration list, submit a pull request only once both CI checks pass and the release is available). The direct repository install link can be used before catalogue approval on supported versions once a release is available.

Official guides: [Integration packaging](https://contributors.home-assistant.io/marketplace/guides/integrations/), [Marketplace validation](https://contributors.home-assistant.io/marketplace/reference/validation/), [Catalogue submission](https://contributors.home-assistant.io/marketplace/guides/catalog/).

## Limitations

The integration requests Auto two minutes ahead of a known tariff end; HA event timing, upstream updates and thermostat response time can delay acknowledgement. If the tariff source reports stale valid-looking data or the installations are offline, exact tariff and physical heating cannot be guaranteed. The latest known cutoff is remembered during a confirmed session; conservative earlier-source selection may miss part of some extended windows. Unknown end starts are opt-in, use the actual independent confirmation, and stop on loss of confirmation. Explicit manual Off/manual preset wins; to set a manual target while the controller is enabled, use the enable switch first. No boiler hardware or car is directly actuated.
