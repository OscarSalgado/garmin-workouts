# Design

## Context

Workout dates come from `get_date(name, race, date)` in `models/date.py`, where `name` is the workout name inside
the YAML, and `read_config` already warns when that name does not match the file stem. So for conforming files the
stem alone determines the date.

## Goals / Non-Goals

**Goals:**
- Daily import runs only parse the files they can act on.
- Offline code paths do not import the HTTP stack.
- No change in which workouts/notes are created, updated or deleted.

**Non-Goals:**
- Rewriting the YAML format or the include mechanism.
- Caching parsed plans on disk.

## Decisions

- **Pre-filter by file stem, not by parsed content.** Reuse `get_date()` on the stem with the plan's race date.
  If the stem does not parse as a plan date, keep the file (safe default). Alternative: parse everything and filter
  `Workout` objects; rejected because parsing is the cost.
- **Window of `[today - 1, today + 14]`.** Covers `update_workouts` (2 weeks ahead) and the calendar window. Past
  items are deleted from the Garmin calendar data, not from plan files, so they are not needed.
- **`CSafeLoader` with fallback**: `Base = getattr(yaml, "CSafeLoader", yaml.SafeLoader)`. `IncludeLoader.__init__`
  relies on `stream.name`, which works with both.
- **Lazy `garminconnect` import** in `account.py`; `get_athlete_config` wrapped in `functools.cache`, with a
  `cache_clear` used by tests that patch the environment.

## Risks / Trade-offs

- [A plan file named by convention but whose inner name differs] -> `read_config` already warns; add a test that
  window filtering and full loading return the same in-window workouts for every plan in `events/planning`.
- [Tests relying on uncached athlete config] -> Provide a fixture that clears the cache.
