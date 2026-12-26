# trainingplan-reset Specification

## Purpose

Defines what `trainingplan-reset` deletes from the Garmin workout library and bounds the requests it makes to do
so, so that a reset costs one library fetch regardless of plan size.

## Requirements

### Requirement: Reset fetches the workout library once
`trainingplan-reset` SHALL fetch the workout library a single time and SHALL delete the same workouts as when it
fetched it twice.

#### Scenario: Reset of a plan
- **WHEN** `trainingplan-reset` runs for a plan
- **THEN** the library listing is requested once
- **AND** every workout of the plan found in it is deleted

#### Scenario: Workout matched by name and by description
- **WHEN** a library workout is selected by the first pass (plan file name) and would also be selected by the second pass (plan name in its description)
- **THEN** it is deleted once, as when the second pass re-listed the library after the first deletions
