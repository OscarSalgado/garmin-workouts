# Tasks

## 1. Verify the stop rule against Garmin

- [ ] 1.1 Count items returned by the current `list_workouts` (read-only run with saved tokens) and by a probe that stops on a short page; counts must match, otherwise stop here and record the observed page-size cap in design.md.

## 2. Listings

- [ ] 2.1 Make `list_workouts` stop after a page shorter than `batch_size`; add mocked-page tests for the three spec scenarios (150 items, exact 100, empty) and assert the request count; `pytest tests/platform` passes.
- [ ] 2.2 Make `list_events` stop after a page shorter than `batch_size` with the same tests; existing `test_list_events` tests still pass.

## 3. Reset

- [ ] 3.1 Materialise the library once in `trainingplan_reset` and reuse it in both passes; add a test asserting `list_workouts` is called once and the same workouts are deleted; `pytest` passes.
