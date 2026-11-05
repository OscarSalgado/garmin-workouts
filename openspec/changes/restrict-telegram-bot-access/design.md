# Design

## Context

The bot is a single-owner tool deployed through `docker-compose.yml`. It shells out to the CLI, which acts on the
owner's Garmin account with cached tokens. There is no notion of users or roles; the only safe default is "only
the owner's chats".

## Goals / Non-Goals

**Goals:**
- No handler performs an action or sends data to a chat outside the allowlist.
- Misconfiguration fails closed (no allowlist means no bot).
- The daily job has a deterministic destination.

**Non-Goals:**
- Multi-user support or per-user permissions.
- Fixing subprocess handling, buttons or scheduling (handled in `fix-telegram-bot-runtime`).

## Decisions

- **Chat-id allowlist, not user-id.** The bot is used in a private chat; chat id covers both private chats and an
  optional owner group. Alternative: user-id allowlist; rejected because the daily job needs a chat id anyway.
- **One guard applied to every handler.** Implement a `restricted` decorator (or a PTB `filters.Chat(chat_ids)`
  passed to each `CommandHandler`/`CallbackQueryHandler`). Prefer `filters.Chat` for commands and an explicit
  check inside the callback handler, because `CallbackQueryHandler` does not take a chat filter.
- **Fail closed at startup.** `main()` logs an error and exits with status 1 if the allowlist is empty, mirroring
  the existing `BOT_TOKEN` check.
- **Daily job targets the allowlist.** `recurrent` iterates over the configured chat ids; no private attributes.

## Risks / Trade-offs

- [Owner forgets to set the variable after upgrading] -> Startup error names the missing variable explicitly.
- [Chat id unknown to the owner] -> README explains how to obtain it (message the bot; rejected id is logged).
