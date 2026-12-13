#!/usr/bin/env python
# pylint: disable=wrong-import-position
# pylance: reportOptionalMemberAccess=false
"""Telegram bot that runs garminworkouts CLI commands on demand and on a daily schedule.

This is built on the python-telegram-bot (PTB v20+) asyncio framework.
"""
import asyncio
import datetime
import logging
import os
import sys

from dateutil import tz

import account

from telegram import __version__ as TG_VER
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler,
                          filters)

from garminworkouts.config import configreader
try:
    from telegram import __version_info__
except ImportError:
    __version_info__ = (0, 0, 0, 0, 0)  # type: ignore[assignment]

if __version_info__ < (20, 0, 0, "alpha", 1):
    raise RuntimeError(
        f"This example is not compatible with your current PTB version {TG_VER}. To view the "
        f"{TG_VER} version of this example, "
        f"visit https://docs.python-telegram-bot.org/en/v{TG_VER}/examples.html"
    )


logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

JOB_NAME = "daily-update"
PLANNING_PATH = os.path.join('.', 'events', 'planning', 'planning.yaml')
MAX_REPLY_CHARS = 4000
MAX_CALLBACK_BYTES = 64
FIXED_COMMANDS: dict[str, list[str]] = {
    'Zones': ['user-zones'],
    'Challenges': ['challenge-signup'],
}
_cli_lock = asyncio.Lock()


def command_timeout() -> float:
    """Timeout in seconds for one CLI run (BOT_COMMAND_TIMEOUT, default 600)."""
    try:
        return float(os.environ.get('BOT_COMMAND_TIMEOUT', '600'))
    except ValueError:
        return 600.0


def read_planning() -> dict:
    return configreader.read_config(PLANNING_PATH) or {}


def plan_args(key: str) -> list[str]:
    """Fixed argv (after ``-m garminworkouts``) for a planning key."""
    if key == 'Races':
        return ['event-import', 'Races']
    return ['trainingplan-import', key]


def resolve_option(option: str) -> list[str] | None:
    """Map callback data to a CLI argv, or None if it is not an offered option."""
    if option in FIXED_COMMANDS:
        return FIXED_COMMANDS[option]
    if option in read_planning():
        return plan_args(option)
    return None


def allowed_chat_ids() -> set[int]:
    return account.get_bot_allowed_chat_ids()


def is_allowed(update: Update) -> bool:
    """True if the update comes from an allowlisted chat; logs the rejected chat id otherwise."""
    chat = update.effective_chat
    chat_id = chat.id if chat is not None else None
    if chat_id is not None and chat_id in allowed_chat_ids():
        return True
    logger.warning("Rejected update from unauthorised chat id: %s", chat_id)
    return False


async def reject_foreign(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Catch-all for messages from chats outside the allowlist: log and stay silent."""
    is_allowed(update)


def is_busy() -> bool:
    return _cli_lock.locked()


async def run_cli(args: list[str]) -> str:
    """Run ``python -m garminworkouts <args>`` and return its tail-truncated output.

    Timeouts kill the process and are reported as text instead of raising.
    """
    async with _cli_lock:
        timeout = command_timeout()
        proc = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "garminworkouts", *args,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        try:
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            return f"Command timed out after {timeout:g} s and was killed."
    output = (stdout or b'').decode('utf-8', errors='replace').strip()
    if not output:
        output = f"Command finished with exit code {proc.returncode} and no output."
    return output[-MAX_REPLY_CHARS:]


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Sends a message with one inline button per available option."""
    planning = read_planning()

    keyboard: list[list[InlineKeyboardButton]] = []
    keyboard.append([InlineKeyboardButton('🏋️ Zones', callback_data='Zones')])
    keyboard.append([InlineKeyboardButton('🏆 Challenges', callback_data='Challenges')])
    for key in planning.keys():
        if len(str(key).encode('utf-8')) > MAX_CALLBACK_BYTES:
            logger.warning("Skipping planning key too long for callback_data: %s", key)
            continue
        keyboard.append([InlineKeyboardButton(key, callback_data=key)])

    reply_markup = InlineKeyboardMarkup(keyboard)

    assert update.message is not None
    await update.message.reply_text("Please choose:", reply_markup=reply_markup)


async def button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Parses the CallbackQuery and runs the selected CLI command."""
    query = update.callback_query

    # CallbackQueries need to be answered, even if no notification to the user is needed
    # See https://core.telegram.org/bots/api#callbackquery
    assert query is not None
    if not is_allowed(update):
        await query.answer("Not authorised.")
        return
    await query.answer()

    option = str(query.data)

    # Allowlist: fixed commands plus planning keys, mapped to fixed argv lists
    args = resolve_option(option)
    if args is None:
        await query.edit_message_text(text=f"Invalid option: {option}")
        logger.warning("Blocked invalid option: %s", option)
        return

    if is_busy():
        await query.edit_message_text(text="Another update is running, try again in a moment.")
        return

    await query.edit_message_text(text=f"Selected option: {option}")
    output = await run_cli(args)

    assert query.message is not None
    await query.message.reply_text(text=output)  # type: ignore


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Displays info on how to use the bot."""
    assert update.message is not None
    await update.message.reply_text("Use /start to use this bot.")


async def _broadcast(context: ContextTypes.DEFAULT_TYPE, chat_ids, text: str) -> None:
    for chat_id in chat_ids:
        try:
            await context.bot.send_message(chat_id, text=text)
        except Exception:  # one unreachable chat must not stop the others
            logger.exception("Could not send message to chat %s", chat_id)


async def _run_and_report(context: ContextTypes.DEFAULT_TYPE, chat_ids, label: str, args: list[str]) -> None:
    await _broadcast(context, chat_ids, 'Updating ' + label)
    try:
        output = await run_cli(args)
    except Exception as exc:  # keep the daily loop alive whatever happens to one plan
        logger.exception("Update of %s failed", label)
        output = f"Update of {label} failed: {exc}"
    await _broadcast(context, chat_ids, output)


async def recurrent(context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_ids = sorted(allowed_chat_ids())
    await _broadcast(context, chat_ids, 'Daily trainingplan update')
    planning = read_planning()

    # Process all plans except 'Races', then 'Races' at the end
    for plan in planning:
        if plan != 'Races':
            await _run_and_report(context, chat_ids, plan, plan_args(plan))

    if 'Races' in planning:
        await _run_and_report(context, chat_ids, 'Races', plan_args('Races'))


def remove_job_if_exists(name: str, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Remove job with given name. Returns whether job was removed."""
    if context.job_queue is not None:
        current_jobs = context.job_queue.get_jobs_by_name(name)
    else:
        current_jobs = []
    if not current_jobs:
        return False
    for job in current_jobs:
        job.schedule_removal()
    return True


def schedule_daily(job_queue, chat_id=None) -> None:
    """Schedule the single named daily update job at 03:00 Europe/Madrid."""
    job_queue.run_repeating(callback=recurrent,
                            first=datetime.time(hour=3, minute=0, second=0,
                                                tzinfo=tz.gettz('Europe/Madrid')),
                            interval=datetime.timedelta(hours=24),
                            name=JOB_NAME,
                            chat_id=chat_id)


async def set_timer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Add (or replace) the daily update job."""
    chat_id = update.effective_message.chat_id if update.effective_message is not None else None
    try:
        job_removed = remove_job_if_exists(JOB_NAME, context)
        if context.job_queue is not None:
            schedule_daily(context.job_queue, chat_id)

        text = "Recurrent workout update successfully set!"
        if job_removed:
            text += " Old one was removed."
        if update.effective_message is not None:
            await update.effective_message.reply_text(text)

    except (IndexError, ValueError):
        if update.effective_message is not None:
            await update.effective_message.reply_text("Usage: Recurrent workout update")


async def unset(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Remove the job if the user changed their mind."""
    job_removed = remove_job_if_exists(JOB_NAME, context)
    text = "Recurrent task successfully cancelled!" if job_removed else "You have no active timer."
    if update.message is not None:
        await update.message.reply_text(text)


def main() -> None:
    """Run the bot."""
    athlete_config = account.get_athlete_config()
    bot_token = athlete_config.get('BOT_TOKEN')
    if not bot_token:
        logging.error("BOT_TOKEN is not configured. Set BOT_TOKEN environment variable.")
        return
    chat_ids = allowed_chat_ids()
    if not chat_ids:
        logging.error("BOT_ALLOWED_CHAT_IDS is not configured. Set it to a comma-separated list of chat ids.")
        sys.exit(1)
    application = Application.builder().token(bot_token).build()

    allowed = filters.Chat(chat_id=chat_ids)
    application.add_handler(CommandHandler("start", start, filters=allowed))
    application.add_handler(CallbackQueryHandler(button))  # checks the allowlist itself
    application.add_handler(CommandHandler("help", help_command, filters=allowed))
    application.add_handler(CommandHandler("set", set_timer, filters=allowed))
    application.add_handler(CommandHandler("unset", unset, filters=allowed))
    application.add_handler(MessageHandler(~allowed, reject_foreign))

    if application.job_queue is not None:
        schedule_daily(application.job_queue)

    # Run the bot until it is stopped (Ctrl-C / SIGTERM make run_polling return)
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
