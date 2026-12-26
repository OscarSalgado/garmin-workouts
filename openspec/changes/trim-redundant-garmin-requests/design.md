# Design

## Context

See proposal.md - Why. `list_workouts` (page size 100) and `list_events` (page size 20) loop until a page is
empty. `trainingplan_reset` calls `list_workouts()` once to index by name and again to scan descriptions; the
generator is consumed twice, so the whole library is paginated twice.

## Goals / Non-Goals

**Goals:**
- Identical items returned, fewer requests.

**Non-Goals:**
- Parallel requests (Garmin rate limiting is treated as fatal).
- Changing `pageIndex` semantics in `list_events`.

## Decisions

- **Stop on `len(page) < page_size`.** Alternative: keep the empty-page stop; rejected because it always wastes
  one request. The exact-multiple case still costs the extra request, which is unavoidable without a total count.
- **Materialise the library once in `trainingplan_reset`** (`library = list(self.list_workouts())`), as
  `command_event_import` already does. Alternative: cache inside `list_workouts`; rejected, a hidden cache would go
  stale within a long-lived bot process.

## Risks / Trade-offs

- [Garmin caps the page size below the requested `limit`, e.g. returns 50 for `limit=100`, so a short page is not
  the last one and the listing is truncated] -> First task verifies against the real API that a full library
  is returned with the new stop rule (compare item counts old vs. new); if the server caps, derive the stop
  from the observed page size or abandon the `list_workouts` part.
- [Same risk for `list_events` with `limit=20`] -> Verify together with the `pageIndex` question once the account
  has enough events; until then keep that part behind the same check.

## Open Questions

- None that change the spec; the page-size verification is a task, not a decision.
