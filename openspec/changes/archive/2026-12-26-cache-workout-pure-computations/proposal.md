# Proposal

## Why

Profiling `settings()` over a 165-file plan shows ~25% of its time in `Workout.__init__`, dominated by
`equivalent_pace` for every step: HR zones are recomputed per step and the same `Time`/`Pace` strings are
parsed ~40k times per three loads. These are pure computations over a handful of distinct inputs.

## What Changes

- HR zone computation is memoised on its numeric inputs (resting HR, max HR, threshold HR), not per call.
- `Time` and `Pace` string-to-seconds parsing is memoised on the string.
- Results are identical to the uncached code; expected gain is ~0.1 s of ~0.66 s per full plan load
  (to be confirmed with `scripts/bench_settings.py`).

## Capabilities

### New Capabilities

### Modified Capabilities
- `plan-loading-performance`: adds the requirement that memoised computations return results identical to the
  uncached ones and do not leak mutable state between workouts.

## Impact

- Code: `garminworkouts/models/workout.py` (`hr_zones`, `convert_HR_to_pace`), `garminworkouts/models/time.py`,
  `garminworkouts/models/pace.py`.
- Tests: `tests/models/test_workout.py` plus new tests for `Time`/`Pace` caching.
- No API, dependency or data-format changes.
