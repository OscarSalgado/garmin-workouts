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
