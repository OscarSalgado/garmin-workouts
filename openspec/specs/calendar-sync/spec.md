# calendar-sync Specification

## Purpose

Defines how scheduled workouts, notes and events are reconciled with the Garmin calendar during the import commands.

## Requirements

### Requirement: Calendar window spans month boundaries
Calendar reconciliation SHALL consider every scheduled item from the previous month up to the end of the update
window, regardless of month boundaries.

#### Scenario: Window crosses into next month
- **WHEN** the import runs on November 28 with a 7-day window
- **THEN** workouts and notes scheduled on December 1–4 are treated as updateable

#### Scenario: First day of the month
- **WHEN** the import runs on the 1st of a month
- **THEN** past plan workouts and notes from the previous month are deleted

### Requirement: No unused Garmin requests during sync
Calendar reconciliation SHALL NOT request per-activity details, and a single import command SHALL list the workout
library at most once.

#### Scenario: Month with recorded activities
- **WHEN** the calendar contains activities
- **THEN** no activity detail request is made

### Requirement: Existing notes receive new content
When a note already exists in the calendar, the sync SHALL update it with the content from the plan file in a
single request and SHALL NOT create a second note.

#### Scenario: Note text changed in the plan
- **WHEN** a plan note's text differs from the note in Garmin
- **THEN** the Garmin note is updated with the new text
- **AND** no additional note is created

### Requirement: Reset tolerates missing descriptions
Training plan reset SHALL skip library workouts that have no description instead of failing.

#### Scenario: Workout without description
- **WHEN** the library contains a workout whose description is null
- **THEN** the reset completes and that workout is not deleted
