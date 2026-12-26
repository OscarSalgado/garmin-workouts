# Design

## Context

See proposal.md - Why. `Workout.hr_zones()` derives zones from `fmin`, the sport's max HR and threshold HR, which
are instance attributes. `Time.to_seconds` / `Pace.to_seconds` parse `'mm:ss'` strings on every call; `Pace` is a
frozen dataclass.

## Goals / Non-Goals

**Goals:**
- Remove repeated identical work with byte-identical output.

**Non-Goals:**
- Caching parsed YAML on disk, or reducing file-open cost (OS-dependent, not code).

## Decisions

- **Memoise on inputs, not on the instance.** A module-level `functools.lru_cache` function keyed by
  `(fmin, fmax, flt)` cannot go stale if an attribute is reassigned. Alternative: per-instance cache; rejected,
  it needs invalidation if `rfmax`/`cfmax`/... are changed after construction.
- **Return fresh lists.** `hr_zones()` returns mutable lists; the cached core returns tuples and `hr_zones()`
  builds new lists/dicts from them, so callers can mutate freely.
- **`lru_cache` on a string-parsing helper** shared by `Time.to_seconds`; `Pace.to_seconds` stays a thin wrapper
  over it. Errors (`ValueError`) are not cached by `lru_cache`, so invalid inputs still raise every time.

## Risks / Trade-offs

- [Gain smaller than estimated] -> Benchmark first; if the full-load time improves less than ~5%, drop the change.
- [`Time`/`Pace` given a non-hashable value now fail with `TypeError` instead of `AttributeError`] -> Accepted: plan YAML only produces strings/numbers; an invalid value still fails loudly on every call.
- [Unbounded growth] -> Use a bounded `maxsize` (a few thousand); distinct pace strings are few.

## Open Questions

- None.

## Measurements

- Before (3 runs, 165 plan files, `scripts/bench_settings.py`, Windows): warm `settings()` 0.49 / 0.47 / 0.52 s.
  Includes ~0.29 s of OS file-open cost that this change cannot affect, so expect a noisy comparison.
- Tests before: `pytest tests/models tests/config` = 4613 passed.
- After (5 runs, same bench): warm `settings()` 0.49 / 0.50 / 0.43 / 0.46 / 0.38 s. Best-of: 0.47 -> 0.38 s (~19%);
  mean 0.49 -> 0.45 s (~8%). File I/O noise is large on this machine.
- CPU view (cProfile, 3 loads of the same plan): `Workout.__init__` 0.469 -> 0.247 s (-47%); whole `settings()`
  1.98 -> 1.61 s (-18%). Above the ~5% abandon threshold, so the change is kept.
- Tests after: full `pytest` = 5020 passed.
