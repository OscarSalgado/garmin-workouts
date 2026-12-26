# Proposal

## Why

Listing the Garmin workout library and the calendar events always costs one HTTP request more than needed
(the pagination loop only stops on an empty page), and `trainingplan-reset` fetches the whole library twice.
Every request is 100-500 ms against Garmin and the project treats rate limiting as a serious failure, so
removing requests that carry no information is the only runtime win left on the network path.

## What Changes

- `list_workouts` and `list_events` stop paginating as soon as a page has fewer items than the page size,
  instead of requesting one more (empty) page.
- `trainingplan_reset` fetches the workout library once and reuses it for both of its passes.
- Out of scope: the unverified `pageIndex` stepping in `list_events` (page number vs. offset), which is a
  correctness question to settle separately.

## Capabilities

### New Capabilities
- `garmin-list-pagination`: how paginated Garmin listings (workout library, calendar events) terminate and how
  many times a command may fetch the same listing.

### Modified Capabilities

## Impact

- Code: `garminworkouts/garmin/garminworkout.py` (`list_workouts`), `garminworkouts/garmin/garminevent.py`
  (`list_events`), `garminworkouts/garmin/garminclient.py` (`trainingplan_reset`).
- Tests: `tests/platform/test_garminevent.py`, `tests/platform/test_platform_event.py`, workout listing and
  reset tests under `tests/platform/` (mocked paged responses).
- No API, dependency or data-format changes.
