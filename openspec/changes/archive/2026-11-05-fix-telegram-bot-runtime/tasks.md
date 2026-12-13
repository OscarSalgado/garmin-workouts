# Tasks

## 1. Buttons and command mapping

- [x] 1.1 Build the callback allowlist from the fixed commands plus `planning.yaml` keys and map each to an argv
  list (`trainingplan-import <key>`, `event-import Races`, `user-zones`, `challenge-signup`).
  Verify: test presses a planning key button and asserts the expected argv; an unknown value is rejected without
  running anything.

## 2. Non-blocking execution

- [x] 2.1 Add `run_cli(args) -> str` using `asyncio.create_subprocess_exec(sys.executable, "-m", "garminworkouts",
  *args, stdout=PIPE, stderr=STDOUT)`, `asyncio.wait_for` with `BOT_COMMAND_TIMEOUT`, kill on timeout, and an
  `asyncio.Lock`. Verify: tests with a fake subprocess cover success, timeout (process killed, message sent) and
  busy lock.
- [x] 2.2 Replace every `subprocess.run` and `open('./debug.log')` in `bot.py` with `run_cli` and reply with its
  output truncated to 4000 characters. Verify: `grep -n "subprocess.run\|debug.log" bot.py` returns nothing.

## 3. Scheduling and entry point

- [x] 3.1 Schedule a single named `daily-update` job in `main()`; make `/set` replace and `/unset` remove it.
  Verify: test calls `/set` twice and asserts exactly one job named `daily-update`.
- [x] 3.2 A failing plan in the daily job logs, reports, and continues with the next plan.
  Verify: test with the first plan timing out still runs the second.
- [x] 3.3 Replace the `__main__` block with a plain `main()` call.
  Verify: `python -O bot.py` with `BOT_TOKEN` unset logs the configuration error (proves `main()` runs).

## 4. Regression

- [x] 4.1 Verify: `pytest -q tests/test_bot.py` passes with no network access and `flake8 bot.py` is clean.
