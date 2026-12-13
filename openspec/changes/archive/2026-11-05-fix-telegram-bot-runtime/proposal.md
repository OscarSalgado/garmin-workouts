# Proposal

## Why

The Telegram bot (`bot.py`) is the production entry point of the Docker image, and several defects make it
unreliable or partly non-functional:

1. **Plan buttons never work.** `/start` builds one button per key in `planning.yaml`, but the callback handler
   only accepts `{'Races', 'Zones', 'Challenges'}` (the allowlist added by `fix-command-injection-bot`), so every
   training-plan button answers "Invalid option".
2. **The event loop is blocked.** Handlers call the synchronous `subprocess.run(...)`; while a Garmin import runs,
   the bot cannot answer anything else.
3. **Timeouts crash the handler.** `timeout=30` is shorter than a typical `trainingplan-import`, and the
   resulting `subprocess.TimeoutExpired` is not caught, so the user gets no answer and the daily loop stops at the
   first slow plan.
4. **Results are read from a shared file.** Output is taken from `./debug.log`, which every CLI run deletes and
   rewrites; concurrent runs (button press during the daily job) read each other's logs. The captured
   stdout/stderr is thrown away, and Telegram rejects messages over 4096 characters (the `except Exception`
   fallback then reports "debug.log is empty").
5. **Duplicate daily jobs.** `main()` schedules the 03:00 job and `/set` schedules another, unnamed one;
   `remove_job_if_exists(str(chat_id))` looks jobs up by a name that is never assigned, so jobs accumulate.
6. **Broken entry point.** `assert main() is not None` raises `AssertionError` when polling stops (e.g. `SIGTERM`
   on `docker stop`), is skipped entirely under `python -O`, and the following `asyncio.run(main())` is invalid
   because `main()` is synchronous.
7. Subprocesses are started with the literal `"python"` instead of `sys.executable`.

## What Changes

- Validate callback data against `{'Zones', 'Challenges'} ∪ planning keys` (still an allowlist; `Races` comes from
  planning) and map each to a fixed argv.
- Run CLI commands with `asyncio.create_subprocess_exec(sys.executable, "-m", "garminworkouts", ...)`, a
  configurable timeout (default 600 s), and kill on timeout with a clear message.
- Reply with the subprocess's own captured output (tail-truncated to Telegram's limit) instead of `debug.log`.
- Serialize CLI runs with an `asyncio.Lock` so the daily job and a button press do not overlap.
- Name the daily job (`daily-update`), schedule it once, and make `/set` / `/unset` act on that name.
- Replace the `__main__` block with `main()`.

## Capabilities

### New Capabilities
- `telegram-bot`: commands, buttons, scheduled update and command execution of the Telegram bot.

### Modified Capabilities

## Impact

- Code: `bot.py`, new `tests/test_bot.py`; README bot section.
- Depends on nothing; can land before or after `restrict-telegram-bot-access` (both touch the handlers, so land
  the access change first to keep the diff small).
