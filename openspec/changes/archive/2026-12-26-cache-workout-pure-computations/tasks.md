# Tasks

## 1. Baseline

- [x] 1.1 Record `python scripts/bench_settings.py` (full load of the default plan, best of 3) in this change's design.md; the number is the before-reference.

## 2. Parsing cache

- [x] 2.1 Memoise the `Time`/`Pace` seconds parsing; add tests for equal results, `ValueError` still raised on invalid input every call, and distinct strings not colliding; `pytest tests/models` passes.

## 3. HR zones cache

- [x] 3.1 Memoise the zone computation on `(fmin, fmax, flt)` and rebuild fresh lists in `hr_zones()`; add tests for two workouts with different thresholds and for caller mutation not leaking; existing workout tests pass.
- [x] 3.2 Add a test that loads a plan with caches cleared and warm and compares every workout payload; `pytest` passes.

## 4. Measure

- [x] 4.1 Re-run `scripts/bench_settings.py`, record the after number in design.md; if the gain is under ~5%, revert and record the decision.
