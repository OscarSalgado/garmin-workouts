import asyncio
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

import bot


class FakeProc:
    def __init__(self, out=b'', delay=0.0, returncode=0):
        self.out, self.delay, self.returncode = out, delay, returncode
        self.killed = False

    async def communicate(self):
        await asyncio.sleep(self.delay)
        return self.out, None

    def kill(self):
        self.killed = True

    async def wait(self):
        return self.returncode


@pytest.fixture
def planning(monkeypatch):
    plans = {'Races': {}, 'PlanA': {}, 'PlanB': {}}
    monkeypatch.setattr(bot, 'read_planning', lambda: plans)
    return plans


@pytest.fixture(autouse=True)
def allowed(monkeypatch):
    monkeypatch.setattr(bot, 'allowed_chat_ids', lambda: {1})


@pytest.fixture
def spawn(monkeypatch):
    """Patch create_subprocess_exec; returns the list of recorded argv and a queue of fake procs."""
    calls, procs = [], []

    async def fake_exec(*argv, **kwargs):
        calls.append(argv)
        return procs.pop(0) if procs else FakeProc(b'ok')

    monkeypatch.setattr(asyncio, 'create_subprocess_exec', fake_exec)
    return SimpleNamespace(calls=calls, procs=procs)


def make_query(data, chat_id=1):
    query = MagicMock()
    query.data = data
    query.answer = AsyncMock()
    query.edit_message_text = AsyncMock()
    query.message.reply_text = AsyncMock()
    return SimpleNamespace(callback_query=query, effective_chat=SimpleNamespace(id=chat_id)), query


def test_plan_button_runs_trainingplan_import(planning, spawn):
    update, query = make_query('PlanA')
    asyncio.run(bot.button(update, MagicMock()))
    assert spawn.calls == [(sys.executable, '-m', 'garminworkouts', 'trainingplan-import', 'PlanA')]
    query.message.reply_text.assert_awaited_once_with(text='ok')


@pytest.mark.parametrize('option,argv', [
    ('Zones', ['user-zones']),
    ('Challenges', ['challenge-signup']),
    ('Races', ['event-import', 'Races']),
])
def test_fixed_and_races_mapping(planning, option, argv):
    assert bot.resolve_option(option) == argv


def test_unknown_option_rejected(planning, spawn):
    update, query = make_query('rm -rf /')
    asyncio.run(bot.button(update, MagicMock()))
    assert spawn.calls == []
    assert 'Invalid option' in query.edit_message_text.await_args.kwargs['text']


def test_timeout_kills_process(monkeypatch, spawn):
    monkeypatch.setenv('BOT_COMMAND_TIMEOUT', '0.05')
    proc = FakeProc(delay=5)
    spawn.procs.append(proc)
    out = asyncio.run(bot.run_cli(['user-zones']))
    assert proc.killed
    assert 'timed out' in out


def test_long_output_is_tail_truncated(spawn):
    spawn.procs.append(FakeProc(b'a' * 5000 + b'END'))
    out = asyncio.run(bot.run_cli(['user-zones']))
    assert len(out) == 4000 and out.endswith('END')


def test_busy_lock_rejects_second_request(planning, spawn):
    async def scenario():
        spawn.procs.append(FakeProc(b'first', delay=0.2))
        first = asyncio.create_task(bot.run_cli(['user-zones']))
        await asyncio.sleep(0.05)
        update, query = make_query('Zones')
        await bot.button(update, MagicMock())
        await first
        return query

    query = asyncio.run(scenario())
    assert len(spawn.calls) == 1
    assert 'already running' in query.edit_message_text.await_args.kwargs['text'] or \
        'Another update is running' in query.edit_message_text.await_args.kwargs['text']


def test_set_twice_keeps_one_named_job():
    jobs = []

    class JobQueue:
        def get_jobs_by_name(self, name):
            return [j for j in jobs if j.name == name and not j.removed]

        def run_repeating(self, callback, first, interval, name, chat_id):
            job = SimpleNamespace(name=name, removed=False)
            job.schedule_removal = lambda: setattr(job, 'removed', True)
            jobs.append(job)

    ctx = SimpleNamespace(job_queue=JobQueue())
    update = SimpleNamespace(effective_message=MagicMock(chat_id=1, reply_text=AsyncMock()))
    asyncio.run(bot.set_timer(update, ctx))
    asyncio.run(bot.set_timer(update, ctx))
    active = [j for j in jobs if not j.removed]
    assert len(active) == 1 and active[0].name == bot.JOB_NAME


def test_daily_job_continues_after_failed_plan(monkeypatch, planning):
    runs = []

    async def fake_run_cli(args):
        runs.append(args)
        if args == ['trainingplan-import', 'PlanA']:
            return 'Command timed out after 1 s and was killed.'
        return 'ok'

    monkeypatch.setattr(bot, 'run_cli', fake_run_cli)
    monkeypatch.setattr(bot, 'allowed_chat_ids', lambda: {7})
    ctx = SimpleNamespace(bot=MagicMock(send_message=AsyncMock()))
    asyncio.run(bot.recurrent(ctx))
    assert runs == [['trainingplan-import', 'PlanA'], ['trainingplan-import', 'PlanB'],
                    ['event-import', 'Races']]


def test_daily_job_survives_exception(monkeypatch, planning):
    runs = []

    async def fake_run_cli(args):
        runs.append(args)
        if args == ['trainingplan-import', 'PlanA']:
            raise OSError('boom')
        return 'ok'

    monkeypatch.setattr(bot, 'run_cli', fake_run_cli)
    monkeypatch.setattr(bot, 'allowed_chat_ids', lambda: {7})
    ctx = SimpleNamespace(bot=MagicMock(send_message=AsyncMock()))
    asyncio.run(bot.recurrent(ctx))
    assert len(runs) == 3


def test_parse_chat_ids():
    import account
    assert account.parse_chat_ids("1, -100200") == {1, -100200}
    assert account.parse_chat_ids("") == set()
    assert account.parse_chat_ids(None) == set()


def test_main_exits_without_allowlist(monkeypatch):
    monkeypatch.setattr(bot, 'allowed_chat_ids', lambda: set())
    monkeypatch.setattr(bot.account, 'get_athlete_config', lambda: {'BOT_TOKEN': 'x'})
    builder = MagicMock()
    monkeypatch.setattr(bot.Application, 'builder', builder)
    with pytest.raises(SystemExit) as exc:
        bot.main()
    assert exc.value.code == 1
    builder.assert_not_called()


def test_foreign_message_is_silent_and_logged(caplog):
    update = SimpleNamespace(effective_chat=SimpleNamespace(id=999), message=MagicMock(reply_text=AsyncMock()))
    with caplog.at_level('WARNING'):
        asyncio.run(bot.reject_foreign(update, MagicMock()))
    update.message.reply_text.assert_not_called()
    assert '999' in caplog.text


def test_foreign_callback_runs_nothing(planning, spawn, caplog):
    update, query = make_query('Zones', chat_id=999)
    with caplog.at_level('WARNING'):
        asyncio.run(bot.button(update, MagicMock()))
    assert spawn.calls == []
    query.message.reply_text.assert_not_called()
    assert '999' in caplog.text


def test_daily_job_sends_to_every_allowed_chat(monkeypatch, planning):
    async def fake_run_cli(args):
        return 'ok'
    monkeypatch.setattr(bot, 'run_cli', fake_run_cli)
    monkeypatch.setattr(bot, 'allowed_chat_ids', lambda: {1, 2})
    send = AsyncMock()
    asyncio.run(bot.recurrent(SimpleNamespace(bot=MagicMock(send_message=send))))
    assert {c.args[0] for c in send.await_args_list} == {1, 2}
