# Design

## Context

See proposal.md - Why. `trainingplan_reset` calls `list_workouts()` once to index by name and again to scan
descriptions; `list_workouts` is a generator, so each call paginates the whole library.

## Goals / Non-Goals

**Goals:**
- Same deletions, half the library requests.

**Non-Goals:**
- Changing pagination termination in `list_workouts` / `list_events`.
- Parallel requests (Garmin rate limiting is treated as fatal).

## Decisions

- **Materialise the library once** (`library = list(self.list_workouts())`) and iterate it in both passes, as
  `command_event_import` already does. Alternative: cache inside `list_workouts`; rejected, a hidden cache would go
  stale within a long-lived bot process.
- **Remember the ids deleted by the first pass and skip them in the second.** Today the second pass re-lists the
  library after those deletions, so a deleted workout never reappears; with one shared list it would be deleted
  twice (a duplicate DELETE request, behaviour of Garmin on it not verified).
- **Do not stop pagination on a short page.** The rule "fewer items than the page size means last page" assumes
  Garmin honours `limit`. A read-only probe returned a 9-item library in one page, which cannot reveal a page cap
  (it only shows the first page is short). With no way to verify, the risk (silently truncated listing, duplicate
  workouts created) outweighs the saving (one request per listing), so it is out of scope.

## Risks / Trade-offs

- [A workout changed or created on Garmin between the two passes is no longer seen by the second pass] -> Acceptable:
  the two passes ran seconds apart in one command, and the library is the user's own.
- [Skipping by id relies on every library item having a workout id] -> Same assumption `delete_workout` already
  makes; covered by the double-match test.

## Open Questions

- None.
