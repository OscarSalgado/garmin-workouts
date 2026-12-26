# Tasks

## 1. Reset

- [x] 1.1 In `trainingplan_reset`, skip the delete in the first pass when the id is already in `deleted_ids`; add a test where several plan workouts share one name and `delete_workout` is called once, plus a test that a library with repeated names deletes the resolved workout once; `pytest tests/platform` passes.
