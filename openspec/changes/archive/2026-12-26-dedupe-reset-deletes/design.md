# Design

## Context

See proposal.md - Why. In `trainingplan_reset` the first pass maps each plan workout name to a library workout
(`existing_workouts_by_name`, last one wins) and deletes it; `deleted_ids` already stops the second pass from
deleting the same id again, but nothing stops the first pass from doing so.

## Goals / Non-Goals

**Goals:**
- At most one DELETE per workout id per run.

**Non-Goals:**
- Changing how names resolve when the library holds duplicate names (last one wins, as today).
- Verifying how Garmin answers a repeated DELETE; avoiding the request makes that irrelevant.

## Decisions

- **Check `deleted_ids` before deleting in the first pass**, the same set the second pass already uses. Alternative:
  deduplicate `workouts` by name first; rejected, it would not cover two names that resolve to the same id.

## Risks / Trade-offs

- [A workout without id would not be deduplicated] -> The check applies only to non-null ids, same as the second
  pass; real library items always carry `workoutId`.

## Open Questions

- None.
