# Spec Delta

## ADDED Requirements

### Requirement: Memoised computations are transparent
Pure computations repeated per workout step (HR zones, duration and pace parsing) MAY be memoised, and SHALL
return exactly the values of the uncached computation without sharing mutable results between workouts.

#### Scenario: Same output as without cache
- **WHEN** a plan is loaded with memoisation enabled and again with it cleared
- **THEN** every workout payload is identical in both loads

#### Scenario: Different athlete thresholds
- **WHEN** two workouts are built with different resting, maximum or threshold heart rates
- **THEN** each one gets HR zones computed from its own thresholds

#### Scenario: Caller mutates a result
- **WHEN** a caller modifies the zone lists it received from one workout
- **THEN** later workouts, and later calls on the same workout, still receive the original zones
