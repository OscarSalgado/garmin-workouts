# Proposal

## Why

Every `trainingplan-import` / `event-import` run (the bot starts one subprocess per plan every day) pays a large
fixed cost before it talks to Garmin. Measured locally on
`trainingplans/Running/Napier/Half/Advanced/*/*.yaml` (165 files):

| Stage | Time |
|---|---|
| Cold `settings()` including imports | 2.64 s |
| Imports of `garminworkouts.models.settings` (`-X importtime`) | 1.81 s, of which `account` → `garminconnect` 1.17 s |
| Warm `settings()` (YAML open + parse + `Workout` build for all 165 files) | 0.76 s |
| Pure-Python `SafeLoader` vs libyaml `CSafeLoader` on the same files | 0.53–0.61 s vs 0.44–0.45 s |

Root causes:

- `settings.py` imports `account`, which imports `garminconnect` (and transitively `curl_cffi`, `requests`) at
  module load only to read athlete values from the environment. Offline commands (`trainingplan-metrics`, tests)
  pay for the whole HTTP stack.
- `settings()` parses and builds **every** file of the plan although `update_workouts` / `update_notes` only act on
  items within the next 14 days (about 14 of 165 files here).
- `IncludeLoader` subclasses the pure-Python `yaml.SafeLoader` although libyaml is available
  (`yaml.__with_libyaml__ == True`).
- `Workout.__init__` calls `account.get_athlete_config()` (re-reading every variable) whenever `fmin` is not passed.

## What Changes

- `account.py` imports `garminconnect` lazily (inside the functions that need it) and caches
  `get_athlete_config()`.
- `settings()` accepts an optional date window; the import commands pass `[today - 1 day, today + 14 days]`, and
  files whose `R{week}_{day}` stem places them outside the window (relative to the race date) are skipped before
  parsing. Files whose names do not follow the convention are always parsed (no behaviour change for them).
- `IncludeLoader` uses `yaml.CSafeLoader` when available, falling back to `SafeLoader`.
- Add a small benchmark script and a pytest guard on the import cost.

## Capabilities

### New Capabilities
- `plan-loading-performance`: performance bounds for loading training plans.

### Modified Capabilities

## Impact

- Code: `account.py`, `garminworkouts/models/settings.py`, `garminworkouts/models/date.py` (stem → date helper),
  `garminworkouts/config/includeloader.py`, `garminworkouts/models/workout.py`, `garminworkouts/__main__.py`.
- `trainingplan-reset` and `trainingplan-metrics` keep loading the full plan (no window).
- Targets (same machine, same plan): warm import-path `settings()` ≤ 0.15 s; `import garminworkouts.models.settings`
  ≤ 0.6 s.
