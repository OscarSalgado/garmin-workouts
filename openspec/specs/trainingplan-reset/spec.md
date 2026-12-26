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

### Requirement: Reset deletes each workout at most once
`trainingplan-reset` SHALL send at most one delete request per workout id in a single run and SHALL end with the
same workouts deleted as when it repeated requests.

#### Scenario: Repeated workout name in the plan
- **WHEN** the plan has several files with the same workout name that resolves to one library workout
- **THEN** that workout is deleted once

#### Scenario: Repeated workout name in the library
- **WHEN** the library holds two workouts with the same name and the plan names it
- **THEN** only the workout the name resolves to is deleted by name, and it is deleted once
