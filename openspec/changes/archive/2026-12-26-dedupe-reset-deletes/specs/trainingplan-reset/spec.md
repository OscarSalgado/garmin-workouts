# Spec Delta

## ADDED Requirements

### Requirement: Reset deletes each workout at most once
`trainingplan-reset` SHALL send at most one delete request per workout id in a single run and SHALL end with the
same workouts deleted as when it repeated requests.

#### Scenario: Repeated workout name in the plan
- **WHEN** the plan has several files with the same workout name that resolves to one library workout
- **THEN** that workout is deleted once

#### Scenario: Repeated workout name in the library
- **WHEN** the library holds two workouts with the same name and the plan names it
- **THEN** only the workout the name resolves to is deleted by name, and it is deleted once
