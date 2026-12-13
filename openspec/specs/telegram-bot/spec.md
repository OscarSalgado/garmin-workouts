# telegram-bot Specification

## Purpose

Defines the commands, buttons, scheduled update and CLI command execution of the Telegram bot.

## Requirements

### Requirement: Every offered option is executable
Each button shown by `/start` SHALL map to a fixed CLI command, and pressing it SHALL run that command. Callback
data that does not match an offered option SHALL be rejected without running anything.

#### Scenario: Training plan button
- **WHEN** the user presses the button for a plan defined in `planning.yaml`
- **THEN** the bot runs `trainingplan-import` for that plan

#### Scenario: Forged callback data
- **WHEN** a callback query carries data that is neither a fixed option nor a planning key
- **THEN** no command is run and the user is told the option is invalid

### Requirement: Commands do not block the bot
CLI commands SHALL run asynchronously with a bounded, configurable timeout, and at most one command SHALL run at a
time.

#### Scenario: Command exceeds the timeout
- **WHEN** a command runs longer than `BOT_COMMAND_TIMEOUT`
- **THEN** the process is killed and the user is told it timed out

#### Scenario: Second request while busy
- **WHEN** a button is pressed while another command is running
- **THEN** the bot answers that an update is already running and does not start a second command

### Requirement: Replies contain the command's own output
The reply to a command SHALL contain the output captured from that command's process, truncated to fit a single
Telegram message.

#### Scenario: Long output
- **WHEN** a command prints more than 4000 characters
- **THEN** the reply contains the last 4000 characters of its output

### Requirement: Single daily update job
The bot SHALL keep at most one scheduled daily update job, and one failing plan SHALL NOT stop the remaining plans.

#### Scenario: Re-arming the timer
- **WHEN** `/set` is sent twice
- **THEN** exactly one daily update job is scheduled

#### Scenario: One plan fails
- **WHEN** a plan import fails or times out during the daily update
- **THEN** the failure is reported and the next plan is still imported
