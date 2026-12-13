# telegram-bot-access Specification

## Purpose

Defines who may operate the Telegram bot and where its scheduled messages go.

## Requirements

### Requirement: Bot only serves allowlisted chats
The Telegram bot SHALL ignore every command and callback query whose chat id is not listed in
`BOT_ALLOWED_CHAT_IDS`, and SHALL NOT run any Garmin command or send any log content in response to it.

#### Scenario: Command from an unknown chat
- **WHEN** a chat that is not in `BOT_ALLOWED_CHAT_IDS` sends `/start`
- **THEN** the bot sends no reply
- **AND** the rejected chat id is logged at `WARNING`

#### Scenario: Button press from an unknown chat
- **WHEN** a callback query arrives from a chat that is not in `BOT_ALLOWED_CHAT_IDS`
- **THEN** no Garmin command is executed
- **AND** `debug.log` content is not sent

#### Scenario: Command from an allowed chat
- **WHEN** a chat listed in `BOT_ALLOWED_CHAT_IDS` sends `/start`
- **THEN** the bot replies with the option keyboard

### Requirement: Bot fails closed without an allowlist
The bot SHALL refuse to start when `BOT_ALLOWED_CHAT_IDS` is missing or empty.

#### Scenario: Allowlist not configured
- **WHEN** the bot starts and `BOT_ALLOWED_CHAT_IDS` is empty
- **THEN** it logs an error naming the variable and exits with a non-zero status

### Requirement: Scheduled updates go to configured chats
The daily training plan update SHALL send its messages to the chats in `BOT_ALLOWED_CHAT_IDS` and SHALL NOT depend
on library-private state.

#### Scenario: Daily job after a restart
- **WHEN** the bot restarts and the daily job fires before any user message
- **THEN** the update messages are delivered to every allowlisted chat
