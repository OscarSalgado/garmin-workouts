# ci-pipeline Specification

## Purpose

Defines what CI runs, when it runs, and what must pass before a CalVer tag or a Docker image is published.

## Requirements

### Requirement: Main branch is verified
Every push to `main` and every pull request that touches code, tests or packaging SHALL run lint and the unit test
matrix.

#### Scenario: Direct push to main
- **WHEN** a commit changing `garminworkouts/` is pushed to `main`
- **THEN** the CI workflow runs lint and the test matrix

### Requirement: Lint covers all application code
The lint step SHALL check `garminworkouts`, `intervalsicu`, `tests`, `bot.py` and `account.py`, and SHALL pass on
`main`.

#### Scenario: Lint on a clean tree
- **WHEN** CI runs on `main`
- **THEN** the lint step exits successfully

### Requirement: Publishing requires green CI
A CalVer tag and a Docker image SHALL only be produced from `main` after the test matrix succeeded.

#### Scenario: CI fails
- **WHEN** the CI run for a commit fails
- **THEN** no tag is created and no Docker image is pushed for that commit

#### Scenario: Pull request run
- **WHEN** CI runs for a pull request
- **THEN** the tag job is skipped

### Requirement: Unit tests run without account secrets
The unit test matrix SHALL NOT receive Garmin credentials or the Telegram bot token.

#### Scenario: Test job environment
- **WHEN** the test matrix runs
- **THEN** `GARMIN_USERNAME`, `GARMIN_PASSWORD` and `BOT_TOKEN` are not set from repository secrets

### Requirement: Supported Python versions are tested
The unit test matrix SHALL include every Python version declared as supported in the package metadata, and the Python
version used by the published Docker image. A failure on any of them SHALL block tagging and image publishing.

#### Scenario: Newest supported Python fails
- **WHEN** the unit tests fail on the newest supported Python version
- **THEN** the CI run fails and no tag is created and no Docker image is pushed

#### Scenario: Docker image Python is covered
- **WHEN** the Docker image is built on a given Python minor version
- **THEN** the unit test matrix has a job for that same minor version

### Requirement: Installs do not require a compiler
Installing the project in CI and in the Docker image SHALL NOT depend on a C compiler or libyaml headers being present
for any dependency that has no prebuilt wheel for the Python version in use.

#### Scenario: Dependency without a wheel
- **WHEN** a dependency has no prebuilt wheel for the Python version under test
- **THEN** the install still succeeds using the dependency's pure-Python fallback
