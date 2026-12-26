# Proposal

## Why

`trainingplan-reset` fetches the whole Garmin workout library twice: it consumes `list_workouts()` once to index
workouts by name and a second time to scan descriptions. Each pass paginates the full library, so the command
issues twice the requests it needs. Garmin rate limiting is treated as a serious failure in this project, so
requests that carry no new information should go.

## What Changes

- `trainingplan_reset` fetches the workout library once and reuses it for both passes.
- Dropped from the original scope: stopping pagination after a short page in `list_workouts` / `list_events`.
  It could not be verified against Garmin (the account library has 9 workouts and no events, so a server-side page
  cap would not show), and a truncated listing would silently create duplicate workouts. The saving was one request.
- Out of scope: the unverified `pageIndex` stepping in `list_events` (page number vs. offset).

## Capabilities

### New Capabilities
- `trainingplan-reset`: what `trainingplan-reset` deletes and how many times it may fetch the workout library.

### Modified Capabilities

## Impact

- Code: `garminworkouts/garmin/garminclient.py` (`trainingplan_reset`).
- Tests: reset tests under `tests/platform/`.
- No API, dependency or data-format changes.
