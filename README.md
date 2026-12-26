# Ember heating boost for Intelligent Octopus Go

**v0.1.0 (early release): validated using Home Assistant Core 2025.12.5 and mocked climate services; no physical thermostat or independent Octopus account has been used to test this portable release.**

Designed primarily for homes with **electric space heating** controlled by EPH Ember and Intelligent Octopus Go. Use otherwise-cheap electricity to temporarily raise an Ember zone during an eligible household import window. This will not make gas or oil fuel cheaper. The automation is deliberately based on the **household off-peak sensor**, not the car charging state. It restores the thermostat's native Auto schedule rather than directly switching a boiler or bypassing its safety controls.

## What it does

- Starts only with enough cheap time remaining (default 35 minutes).
- Continues an active boost until the two-minute buffer before the confirmed window ends.
- Rechecks when the tariff/end sensor changes and every minute (the scheduled cutoff is minute-resolution; upstream device/API response can lag). An unknown or expired end, loss of the cheap signal, disabled boost, or selected overnight/away pause restores Auto. If the climate entity is unavailable, it attempts recovery when reporting resumes.
- Uses the selected temperature (12–24 °C, further constrained by the device's own limits) and won't start by lowering an already higher setpoint.
- Can account for booked Happy Hours only if you supply a separately verified combined household cheap/free sensor and its corresponding dynamically merged end timestamp.
- Leaves an explicitly switched-off zone off; a normal manual schedule preset is required before starting. For manual overrides, turn **Enable heating boost** off first and wait for the automation to release its active marker.

## Requirements

- Home Assistant 2025.12 or later (Core 2025.12.5 configuration and automation execution validated; check your installed version).
- EPH Ember integration with a Celsius climate entity and a working native schedule preset, usually `Auto` (verify exact case and behaviour on your entity).
- [Home Assistant Octopus Energy integration](https://github.com/BottlecapDave/HomeAssistant-OctopusEnergy) with a functioning **Off Peak Electricity** binary sensor for the relevant electricity meter and valid `current_end` attribute. On Intelligent Go, check the integration's [account and dispatch configuration](https://bottlecapdave.github.io/HomeAssistant-OctopusEnergy/setup/account/) and actual tariff terms. An EV charging dispatch does not always qualify household consumption; do not treat planned slots, or any EV charging current, as proof of a reduced home rate. Data can lag or be withdrawn and the provider can change billing eligibility.
- A dedicated active-state toggle/helper plus user settings, described below.

## Install (review and test before relying on it)

1. Back up Home Assistant. Open Developer Tools → States. Confirm that your climate entity has the desired native schedule preset, Celsius temperatures and min/max attributes, and that your household off-peak binary sensor has a valid `current_end` during an actual cheap slot. Never use stale or unconfirmed data as a cheap signal.
2. Create four Toggle helpers and two Number helpers (Settings → Devices & services → Helpers), using the IDs and recommended ranges in [helpers.yaml](helpers.yaml), or install the example as your own Home Assistant YAML package. Set the minimum to 35 and target to a comfortable value. Leave Enable boost off and its dedicated active marker off initially. The number helpers restore your settings after a restart; set the initial values in the UI before enabling.
3. Create a timestamp template sensor from [cheap-end-template.yaml](cheap-end-template.yaml); substitute your meter's actual entity ID. Test its availability and timestamp format while on peak and off peak. It should be unavailable outside a cheap window. Do not hardcode dispatch times.
4. Copy `ember_iog_boost.yaml` to your Home Assistant automation blueprint directory, or import it using [the blueprint on GitHub](https://github.com/cdp1963/ember-iog-heating-boost/blob/main/ember_iog_boost.yaml) (Settings → Automations & scenes → Blueprints → Import Blueprint). Read [HA blueprint import instructions](https://www.home-assistant.io/docs/automation/using_blueprints/).
5. Create one automation from the blueprint. Select your thermostat, tariff signal, end sensor, all six helpers, optionally the people whose presence determines whether you are away, and the normal preset. For multiple heating zones, use separate active and settings helpers and automation instances.
6. Optionally paste [the example dashboard card](dashboard-card.yaml) into a manual card. Replace the two placeholder sensor IDs. The card does not expose the internal active marker as a switch.
7. Test with a supervised cheap window, a conservative target and the enable switch. Inspect Automation Traces and the actual thermostat response. Verify that turning off the boost restores Auto, the approximately 2-minute cutoff works, and an early tariff withdrawal ends the boost. Never rely solely on a simulation to verify physical heating. Do not fake live tariff entities or operate real heating to test outside a suitable window. If the integration cannot confirm the zone has restored the schedule, manually check the physical controller.

## Happy Hours and adjacent slots

The integration's normal off-peak signal is separate from Octoplus free electricity sessions. If you already have reliable combined household cheap/free eligibility, select those helpers instead. The end sensor must be the end of the confirmed **contiguous** cheap/free window (including adjacent or overlapping confirmed slots), not the end of the next scheduled EV dispatch. If no end is verifiable, the helper must be unavailable. The example deliberately does not assume that every booking or offer is free, and does not opt anyone into promotions.

## Rollback and limitations

Turn off Enable boost and confirm the automation has returned Ember to Auto and cleared its active marker. Then disable or remove the automation and helpers. If HA or Ember is offline, use the thermostat's local controls to verify or restore its normal schedule. The automation is not a hardware safety controller; existing boiler/thermostat protection remains essential. Any reliance on smart tariff status depends on the upstream API and integration reporting correctly. If the data is valid-looking but stale, HA cannot guarantee that the tariff is still cheap.

The portable blueprint was instantiated in a separate Home Assistant Core 2025.12.5 environment, passed Core configuration validation and executed ten control scenarios against mocked climate services. The HTTP/UI portions of the isolated installation were unavailable under the test environment's network restrictions; no independent physical Ember / Octopus end-to-end test has been performed. See [VALIDATION.md](VALIDATION.md). No appliance, tariff, EV or real thermostat is controlled by downloading these files.

Unofficial community project, not affiliated with Octopus Energy, EPH or Home Assistant. No credentials or household-specific IDs are included. Licensed under the [MIT licence](LICENSE).
