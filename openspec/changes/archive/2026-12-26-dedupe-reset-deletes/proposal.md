# Proposal

## Why

`trainingplan-reset` can send the same DELETE request more than once. When the plan has several files whose workout
name is the same, or the library holds workouts with repeated names, the first pass resolves each name to one
library workout and deletes that id once per occurrence. A dry run against the real library produced 14 deletions
for 9 distinct workouts. Repeated requests on an id that is already gone add no value and risk errors and Garmin
rate limiting.

## What Changes

- `trainingplan_reset` deletes each workout id at most once per run, in both passes.
- No change to which workouts end up deleted.

## Capabilities

### New Capabilities

### Modified Capabilities
- `trainingplan-reset`: adds the requirement that one reset sends at most one DELETE per workout.

## Impact

- Code: `garminworkouts/garmin/garminclient.py` (`trainingplan_reset`).
- Tests: reset tests in `tests/platform/test_platform_trainingplan.py`.
- No API, dependency or data-format changes.
