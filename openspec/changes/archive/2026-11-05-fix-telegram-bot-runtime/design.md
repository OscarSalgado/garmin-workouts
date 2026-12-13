# Design

## Context

PTB v20+ is fully asyncio; handlers run on one event loop. The bot only orchestrates the CLI, which logs to stdout
and to `./debug.log`.

## Goals / Non-Goals

**Goals:**
- Every button shown by `/start` works.
- A slow Garmin call never freezes the bot or kills the daily loop.
- Each reply contains the output of the command that was run, and only that.

**Non-Goals:**
- Calling `garminworkouts` in-process instead of via subprocess (bigger refactor; subprocess keeps isolation).
- Access control (see `restrict-telegram-bot-access`).

## Decisions

- **Allowlist = fixed commands + planning keys**, re-read from `planning.yaml` per press, mapped to argv lists. No
  string ever reaches a shell (`create_subprocess_exec`, not `_shell`).
- **`asyncio.create_subprocess_exec` + `asyncio.wait_for`** with `BOT_COMMAND_TIMEOUT` (default 600 s). On timeout,
  `proc.kill()` and reply "timed out after N s".
- **Captured stdout+stderr** (`stderr=STDOUT`) is the reply; keep the last 4000 characters. `debug.log` stays as
  the CLI's own file, the bot no longer reads it.
- **One `asyncio.Lock`** around command execution; a press while busy answers "another update is running".
- **Named job.** `JOB_NAME = "daily-update"`; `main()` schedules it via `run_daily(time=03:00 Europe/Madrid)`;
  `/set` replaces it, `/unset` removes it.

## Risks / Trade-offs

- [Longer timeout keeps a hung Garmin call alive for 10 min] -> Lock + "busy" reply makes it visible; the HTTP
  timeouts change (`add-http-timeouts`) bounds the CLI side.
- [Planning keys may contain characters invalid in callback_data (>64 bytes)] -> Skip and log such keys.
