# Proposal

## Why

`bot.py` registers `/start`, `/set`, `/unset` and the inline-button handler with no check on who is talking to
it. Anyone who finds the bot's username can:

- trigger writes on the owner's Garmin account (`event-import Races`, `challenge-signup`, `user-zones`);
- receive the full contents of `debug.log`, which holds the Garmin full name, display name, workout and event
  names and any error text;
- schedule or cancel the daily job.

Telegram bot usernames are public and enumerable, so this is the most severe exposure in the repo. The daily
job also picks its target chat from a private PTB attribute (`application._chat_ids_to_be_updated_in_persistence`),
which is empty after a restart and raises `StopIteration`, so the owner's chat is not a stable concept today.

## What Changes

- Add a required `BOT_ALLOWED_CHAT_IDS` setting (comma-separated chat ids) read through `account.py`.
- Every handler rejects updates whose `effective_chat.id` is not in the allowlist, silently for commands and with
  a short "not authorised" answer for callback queries, and logs the rejected chat id at `WARNING`.
- The bot refuses to start when the allowlist is empty or missing.
- The daily job sends to the configured chat ids instead of reading a private PTB attribute.
- Document the setting in `.env.example`, `docker-compose.yml` and `README.md`.

## Capabilities

### New Capabilities
- `telegram-bot-access`: who may operate the Telegram bot and where its scheduled messages go.

### Modified Capabilities

## Impact

- Code: `bot.py`, `account.py` (`get_athlete_config` or a new `get_bot_config`), `.env.example`,
  `docker-compose.yml`, `README.md`, new `tests/test_bot.py`.
- Breaking for deployments: the bot will not start until `BOT_ALLOWED_CHAT_IDS` is set.
- Out of scope: the bot's functional bugs (see `fix-telegram-bot-runtime`).
