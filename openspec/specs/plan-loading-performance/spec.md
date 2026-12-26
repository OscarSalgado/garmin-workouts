# plan-loading-performance Specification

## Purpose

Performance bounds for loading training plans: which plan files the import commands parse, which modules offline code paths import, and which YAML loader is used.

## Requirements

### Requirement: Import commands load only actionable plan files
`trainingplan-import` and `event-import` SHALL skip parsing plan files whose conventional name places them outside
the sync window, and SHALL produce exactly the same in-window workouts and notes as a full load.

#### Scenario: Large plan, daily import
- **WHEN** `trainingplan-import` runs for a 165-file plan
- **THEN** only files dated within the window, plus files without a conventional name, are parsed
- **AND** the workouts created or updated are the same as with a full load

#### Scenario: Reset and metrics
- **WHEN** `trainingplan-reset` or `trainingplan-metrics` runs
- **THEN** the full plan is loaded

### Requirement: Offline modules do not load the HTTP stack
Importing the plan-loading modules SHALL NOT import `garminconnect`.

#### Scenario: Import of settings
- **WHEN** `garminworkouts.models.settings` is imported
- **THEN** `garminconnect` is not in `sys.modules`

### Requirement: YAML parsing uses the native loader when available
Plan YAML SHALL be parsed with libyaml's loader when PyYAML provides it, with identical results to the pure-Python
loader.

#### Scenario: libyaml available
- **WHEN** `yaml.__with_libyaml__` is true
- **THEN** `IncludeLoader` derives from `yaml.CSafeLoader`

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
