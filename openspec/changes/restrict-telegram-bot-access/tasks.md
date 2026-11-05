# Tasks

## 1. Configuration

- [ ] 1.1 Read `BOT_ALLOWED_CHAT_IDS` (comma-separated integers) through `account.py` and expose it as a
  `set[int]`. Verify: unit test parses `"1, -100200"` into `{1, -100200}` and an empty value into `set()`.
- [ ] 1.2 Make `bot.main()` exit with status 1 and a clear log line when the allowlist is empty.
  Verify: test with the variable unset asserts `SystemExit(1)` and that `Application.builder` is never called.

## 2. Guard every entry point

- [ ] 2.1 Restrict `/start`, `/help`, `/set`, `/unset` to the allowlist with `filters.Chat`.
  Verify: test sends an update from a foreign chat id and asserts no reply and a `WARNING` log with that id.
- [ ] 2.2 Reject callback queries from foreign chats before any subprocess runs.
  Verify: test asserts `subprocess.run` (or its async replacement) is not called for a foreign chat.

## 3. Scheduled job

- [ ] 3.1 Make `recurrent` send to the configured chat ids and remove the use of
  `_chat_ids_to_be_updated_in_persistence`. Verify: `grep _chat_ids_to_be_updated_in_persistence bot.py` returns
  nothing; test runs `recurrent` with a fresh application and asserts one message per allowed chat.

## 4. Docs

- [ ] 4.1 Add `BOT_ALLOWED_CHAT_IDS` to `.env.example`, `docker-compose.yml` and the README bot section, including
  how to discover a chat id. Verify: `grep -l BOT_ALLOWED_CHAT_IDS .env.example docker-compose.yml README.md` lists
  all three files.
- [ ] 4.2 Run the suite. Verify: `pytest -q tests/test_bot.py` passes without network access.
