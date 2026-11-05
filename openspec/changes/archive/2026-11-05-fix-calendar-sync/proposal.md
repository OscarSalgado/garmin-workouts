# Proposal

## Why

`GarminClient` (`garminworkouts/garmin/garminclient.py`) drives the daily `trainingplan-import` and `event-import`
runs. Its calendar logic has correctness gaps and wasted requests:

1. **Month boundary.** `get_calendar(date, days=7)` fetches only `/calendar-service/year/{y}/month/{m}` for the
   current month. In the last 6 days of a month, workouts and notes scheduled early next month are not seen, so they
   are not updated; and from the 1st, past items of the previous month are never cleaned up.
2. **N+1 activity lookups thrown away.** For every `activity` item in the month it calls
   `get_activity_workout(id)` to build `checkable_elements`, but both callers discard that value (`ue, _, ne` and
   `ue, _, _`). That is one extra Garmin request per recorded activity, every run.
3. **Notes are never updated.** `update_notes` for an existing note PUTs `existing_note` unchanged (the new note
   content is never sent) and then POSTs the same payload again with `save_note`.
4. **Crash on workouts without description.** `trainingplan_reset` evaluates
   `plan in existing_workout.get('description')`, which raises `TypeError` when the description is `None`
   (`update_workouts` already guards this case).
5. `list_workouts()` (full paginated library) is fetched twice per `event-import` run (`update_events` and
   `update_workouts`).

## What Changes

- `get_calendar` fetches every month touched by `[date - 1 month, date + days]` and merges the items (deduplicated
  by id).
- Remove the activity lookups (and the unused second tuple element), or make them opt-in behind a parameter.
- `update_notes` builds the payload from the new `Note` (keeping the existing id) and sends a single PUT.
- Guard the description lookup in `trainingplan_reset`.
- Fetch the workout library once per command and pass it to `update_events`/`update_workouts`.

## Capabilities

### New Capabilities
- `calendar-sync`: how scheduled workouts, notes and events are reconciled with the Garmin calendar.

### Modified Capabilities

## Impact

- Code: `garminworkouts/garmin/garminclient.py`, `garminworkouts/__main__.py` (callers), tests in
  `tests/platform/test_garminclient.py` and `tests/platform/test_platform_calendar.py`.
- Fewer Garmin requests per run (−1 per activity in the month, −1 full library listing on `event-import`).
