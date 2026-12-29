# Changelog

## v0.2.0b2 — Marketplace beta documentation and identity

- Identify and credit both prerequisites: UtzR EPH Controls Ember (MQTT branch) and BottlecapDave Octopus Energy.
- Original ember-orange octopus mark and prominent independence disclaimer.
- No heating-control logic changes from v0.2.0b1.

## v0.2.0b1 — Marketplace integration (development candidate)

- Install via Marketplace and configure through a form. Integration-owned switch/number controls and status replace manually created helpers.
- Starts disabled, validates actual meter selection, separate free confirmation and EPH schedule, retains per-zone ownership durably.
- Serialized state reconciliation, fresh tariff checks, conservative cutoff, recovery after delayed native Auto/target confirmation.
- Explicit manual Off, separate zones, reconfigure and unload only after safe restoration; model and real Core mocked-service tests.
- Original v0.1.2 candidate blueprint kept as an alternative; no existing installation is migrated automatically.

## v0.1.2 — candidate, 29 December 2026

- Recheck actual eligibility immediately before both setpoint and native Boost commands, avoiding a queued renewal racing a tariff end.
- Require raw household off-peak or independent confirmed free-session when a combined signal is selected.
- Restore the current EPH weekly schedule target and verify both target and Auto before clearing ownership; retain ownership through delayed acknowledgement.
- Add import badge, migration/rollback guidance and regression scenarios.

Live observation: advance Auto request at 05:28 timed out; recovery on actual end confirmed normal Auto/target at 05:30:06. Boiler was already idle before cutoff. This proves recovery, not guaranteed advance confirmation.

## v0.1.1 — 27 December 2026

- Use Ember's native timed Boost instead of a temporary Auto setpoint, which may revert to the programmed temperature.
- Renew expired native Boost only while household cheap electricity remains confirmed; do not reset a working Boost unnecessarily.
- Supplement the calculated window end with the native household meter's `current_end` while that meter reports off-peak.
- Optionally continue/start on a confirmed cheap signal when the end time is genuinely unknown. The new policy defaults to enabled; set it to false to retain v0.1.0's strict known-end behaviour.
- Prevent restarting the same unknown-end window after release; known expired timestamps are not treated as unknown.
- Recheck eligibility and the thermostat's reported target before activating native Boost; release ownership after confirmed schedule restoration, and respect explicit manual/off states.
- Expand installation, migration, rollback and test documentation; distinguish an unknown end on the dashboard.

Live evidence from one installation: native one-hour renewal occurred during a confirmed cheap window; the original Auto schedule was restored at 15:58, with cheap electricity ending at 16:00. This validates the approach, not every possible installation. The portable release was tested independently using mocked climate services; see VALIDATION.md.

## v0.1.0 — 26 December 2026

Initial pre-release: portable blueprint, helper examples, dashboard card and isolated timing tests.
