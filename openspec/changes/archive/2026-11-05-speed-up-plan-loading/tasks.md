# Tasks

## 1. Baseline

- [x] 1.1 Add `scripts/bench_settings.py` printing cold import time and warm `settings()` time for a given plan glob.
  Verify: on `trainingplans/Running/Napier/Half/Advanced/*/*.yaml` it reports values close to the proposal's
  baseline (≈1.8 s import, ≈0.76 s warm).

## 2. Lazy imports and cached config

- [x] 2.1 Move `from garminconnect import Garmin` inside the functions in `account.py` that use it, and cache
  `get_athlete_config()`. Verify: `python -X importtime -c "import garminworkouts.models.settings"` shows no
  `garminconnect` line.
- [x] 2.2 Pass athlete values explicitly where `Workout(...)` falls back to `account.get_athlete_config()`.
  Verify: `pytest -q tests/models` passes.

## 3. Window filtering

- [x] 3.1 Add a stem → date helper in `models/date.py` reusing `get_date`. Verify: unit tests for `R3_2`, `21_1`
  and non-conforming names (returns `None`).
- [x] 3.2 Add an optional `window: tuple[date, date] | None` to `settings()`/`planning_workout_files()` and pass it
  from `command_trainingplan_import` and `command_event_import`. Verify: test asserts that the in-window workouts
  are identical with and without the window for every plan in `events/planning/sample_planning.yaml`-style fixtures.

## 4. Faster YAML

- [x] 4.1 Base `IncludeLoader` on `CSafeLoader` when available. Verify: `pytest -q tests/config` passes and the
  benchmark shows lower warm time.

## 5. Targets

- [x] 5.1 Verify with the benchmark: warm windowed `settings()` ≤ 0.15 s and settings import ≤ 0.6 s on the
  baseline machine; full suite `pytest -q` shows no new failures.
