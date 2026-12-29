# Ember IOG Heating Boost

<img src="custom_components/ember_iog_boost/brand/icon.png" width="88" alt="Ember IOG Heating Boost icon">

**Free, open-source electric heating boost for EPH Ember and Intelligent Octopus Go.**

Independent community project. Not affiliated with or endorsed by EPH Controls, Ember or Octopus Energy.

> **Beta v0.2.0b2 — early tester release.** Select the beta version in Marketplace (include pre-releases if necessary). The installer and catalogue validation are still being verified. Please do not replace a working automation until you can supervise the first test.

## Install in Home Assistant

First install and configure both upstream integrations listed under [What you need](#what-you-need).

[![Install with Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=cdp1963&repository=ember-iog-heating-boost&category=integration)

1. Press **Install with Home Assistant Marketplace**. Connect GitHub if prompted, select the beta version, and add/install this integration. Marketplace is built into Home Assistant 2026.11 and later; an older system may use its previous custom integration manager.
2. Open **Settings → Devices & services → Add integration → Ember IOG Heating Boost** (or use the setup link below).
3. Choose your Ember thermostat and your actual household Octopus off-peak sensor. Set the boost temperature and minimum cheap minutes. Confirm the meter selection.
4. Review the device controls. The integration starts **disabled**. With the thermostat in its normal Auto schedule, supervise one cheap window before relying on it. Turn on **Enable heating boost** when ready.

[![Set up integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=ember_iog_boost)

No YAML. No six manually-created helpers. No API keys beyond those already configured in your existing integrations.

## What it does

- Starts native one-hour Ember Boost when confirmed household electricity is cheap and sufficient time remains (35 minutes by default).
- Continues through the remaining cheap time even when that is less than 35 minutes, renewing the native timed Boost only if needed.
- Requests return to Auto two minutes before the known end, or immediately when cheap eligibility ends unexpectedly. Checks that the scheduled temperature really returns **before** clearing ownership.
- Optional overnight pause, away guard, and a deliberate opt-in for genuinely unknown end times. When sources disagree, uses the earlier confirmed end; it remembers a previously reported end if the source disappears while cheap.
- Each thermostat has its own enable switch, target, minimum, pause settings, visible boost ownership, control status and current known cheap end.

## What you need

- Home Assistant Core 2025.12 or later; the new Marketplace interface requires a newer Home Assistant version. The candidate passed isolated tests on Core 2025.12.5 and 2026.12.0, including current Marketplace manifest validators. Actual Marketplace installation is still being verified.
- **[EPH Controls Ember by UtzR (MQTT branch)](https://github.com/UtzR/ephember/blob/mqtt/README.md)** (v3.10 on the maintainer’s existing setup). Install and configure this custom integration first, following its own documentation. It replaces Home Assistant’s built-in EPH Controls integration; the built-in integration alone is not confirmed compatible. It must expose an existing climate entity in Celsius, HVAC Heat, native schedule (usually `Auto`) and native timed Boost (usually `boost`). It must provide the weekly `schedule` attribute, including each day's time/temperature pairs. Use the exact offered preset names. An unsupported zone will not be forced to heat.
- **[Octopus Energy integration by BottlecapDave](https://github.com/BottlecapDave/HomeAssistant-OctopusEnergy)** with the functioning **Off Peak Electricity** binary sensor of your electricity meter. Make sure it correctly represents your household's eligible import tariff and that its `current_end` is accurate. A future EV dispatch or a charging car alone **does not prove cheap household electricity**.
- Electric space heating. This does not make gas or oil cheaper.

Our project works alongside these two integrations; it does not replace them or connect directly to Ember or Octopus. Thanks to their maintainers.

## Device controls

| Control | What it does |
|---|---|
| Enable heating boost | Enables automatic boost; turn off to return to the programme. |
| Boost temperature | Choose a conservative Celsius target, within the thermostat's permitted limits. |
| Minimum cheap minutes | Minimum duration to start a boost, not a stop threshold. |
| Overnight pause | No boost between 22:00 and 03:00 while on. |
| Skip when away | Uses explicitly selected household residents. Unknown presence does not count as away. |
| Allow unknown end | Off initially; when deliberately enabled, a fresh confirmed cheap period can boost without a known end. No advance cutoff can be calculated then. |
| Boost ownership / handback pending | Read-only. On while controlling the zone or awaiting restoration. |
| Control status | Explains why the integration is waiting, boosting, or restoring. |
| Current cheap period end | Known end of the currently confirmed cheap window, if any. |

You can add the device's entities directly to any dashboard using Home Assistant's built-in entity cards. Reconfigure the selected tariff/source options via the integration menu while disabled and after confirming normal Auto. Add another integration entry for a separate heating zone. Duplicate entries controlling the same zone are rejected.

### Happy Hours and other confirmed free periods

For ordinary Intelligent Go, select the meter only; additional fields are optional. If you already maintain a reliable combined cheap/free sensor, select the actual raw household meter **and** the combined signal. Add a separately confirmed *active* free-session sensor if applicable. It must not be an upcoming booking. An optional timestamp sensor can supply the current confirmed end. Both the combined and independent confirmations must permit the boost. The earlier of any competing ends is used so an old helper cannot extend a raw-meter cutoff.

## Migration and safety

If you already use this project's blueprint, turn off its enable helper, wait for the physical Ember controller to report Auto and the programmed temperature, and disable its automation. Do not run the blueprint and integration together against the same thermostat. Back up Home Assistant. Install the new integration disabled, configure it, then test a supervised cheap period. The original files remain available for rollback in [Legacy blueprint instructions](docs/BLUEPRINT.md).

If you want to manually change the target, turn off the enable switch and let handback complete first. Explicit manual Off and unrelated presets are respected and the integration does not take over another manually started Boost. Auto/native Boost expiration cannot always be distinguished from a manual cancellation, so use the enable switch for manual control.

If handback is not confirmed, the ownership marker stays on and the status tells you to check the thermostat. The integration retries while it is running. If Home Assistant, Ember or Octopus is offline, it cannot guarantee tariff status or thermostat response; check the physical controls. Native Ember Boost is time-limited by the controller. Never remove or update the integration until you have disabled it and verified normal Auto and the scheduled target; forced removal cannot guarantee further recovery. This is not a boiler safety controller and does not override hardware protection.

## Open source

The integration is unofficial and is not affiliated with EPH, Octopus Energy or Home Assistant. Licensed under MIT, free for everyone. No telemetry, household details, or additional cloud account. Native integrations may still use their own cloud APIs.

See [validation and release checklist](docs/MARKETPLACE_VALIDATION.md), [technical design](DESIGN.md), [legacy blueprint](docs/BLUEPRINT.md), and [changelog](CHANGELOG.md). Report bugs on [GitHub Issues](https://github.com/cdp1963/ember-iog-heating-boost/issues) without posting credentials or personal entity IDs.
