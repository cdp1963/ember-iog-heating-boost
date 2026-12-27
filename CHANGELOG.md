# Changelog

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
