# Tasks

## 1. Calendar window

- [x] 1.1 Make `get_calendar` request every month overlapping `[date - 1 month, date + days]` and merge items by
  id. Verify: test with `date = 2026-11-28` and mocked responses asserts requests for months 9, 10 and 11 (Garmin's
  0-based months for Oct, Nov, Dec) and that a workout on 2026-12-02 is returned as updateable.
- [x] 1.2 Test that a past item from the previous month is deleted when `date` is the 1st.

## 2. Remove wasted requests

- [x] 2.1 Drop the `activity` branch and `checkable_elements`; return `(updateable, notes)` and update callers.
  Verify: test with activity items asserts `get_activity_workout` is never called.
- [x] 2.2 Fetch `list_workouts()` once in `command_event_import` and pass it to `update_events` and
  `update_workouts`. Verify: test asserts one `list_workouts` call per `event-import`.

## 3. Correctness fixes

- [x] 3.1 In `update_notes`, PUT the payload created from the new `Note` with the existing note id, and remove the
  extra `save_note`. Verify: test asserts one PUT whose body contains the new note text and no POST.
- [x] 3.2 Guard `existing_workout.get('description') or ''` in `trainingplan_reset`.
  Verify: test with a `None` description does not raise and does not delete the workout.

## 4. Regression

- [x] 4.1 Verify: `pytest -q tests/platform` passes without network access.
