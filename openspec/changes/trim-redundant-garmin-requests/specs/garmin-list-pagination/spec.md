# Spec Delta

## Purpose

Defines when paginated Garmin listings stop requesting pages and how often one command may fetch the same
listing, so that listings return the same items with the fewest HTTP requests.

## ADDED Requirements

### Requirement: Listings stop after the last page
A paginated listing SHALL return the same items as before and SHALL NOT request a page after one that holds fewer
items than the requested page size.

#### Scenario: Short final page
- **WHEN** the workout library has 150 items and the page size is 100
- **THEN** exactly 2 requests are made and all 150 items are returned

#### Scenario: Exact multiple of the page size
- **WHEN** the library has exactly 100 items and the page size is 100
- **THEN** a second request is made, it returns no items, and the listing ends

#### Scenario: Empty listing
- **WHEN** the first page is empty
- **THEN** one request is made and the listing is empty

### Requirement: Reset fetches the workout library once
`trainingplan-reset` SHALL fetch the workout library a single time and SHALL delete the same workouts as when it
fetched it twice.

#### Scenario: Reset of a plan
- **WHEN** `trainingplan-reset` runs for a plan
- **THEN** the library listing is requested once
- **AND** every workout of the plan found in it is deleted
