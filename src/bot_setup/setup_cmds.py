import logging
import difflib
from telegram import Update, BotCommand
from telegram.ext import Application, ContextTypes
from src.utils.constants import CONSTANTS

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

VALID_COMMANDS = ["start", "help", "overview", "earnings", "sentiment"]

import redis.asyncio as redis
from src.utils.free_enforcer import FreeEnforcer

from .bot_utils import _uid, _uname, _parse_overview_args, _send_long



async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    logging.info("User %s (%s) invoked /start", _uid(update), _uname(update))
    await update.message.reply_text("Hi! Use /help to see available commands.")

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    logging.info("User %s (%s) invoked /help", _uid(update), _uname(update))
    await update.message.reply_text(
        "Available commands:\n"
        "/start - greet\n"
        "/help - show this message\n"
        "/overview <company> [SYMBOL] - show overview\n"
        "/earnings <SYMBOL> - upcoming & recent earnings\n"
        "/sentiment <SYMBOL> - quick sentiment snapshot\n"
        "/research <question> - web research via agent"
    )
    
async def unknown_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id, username = _uid(update), _uname(update)
    text = (update.message.text or "").strip()
    token = text.split()[0] if text else ""
    cmd = token.split("@")[0].lstrip("/").lower()
    logging.info("User %s (%s) sent unknown command: %r", user_id, username, cmd)

    match = difflib.get_close_matches(cmd, VALID_COMMANDS, n=1, cutoff=0.6)
    if match:
        await update.message.reply_text(f"Unknown command '/{cmd}'. Did you mean '/{match[0]}'?")
    else:
        await update.message.reply_text("Invalid command. Please use /help.")

async def post_init(app: Application):
    # Redis connection + enforcer
    r = redis.from_url(CONSTANTS.REDIS_URL, decode_responses=True)
    app.bot_data["redis"] = r
    app.bot_data["enforcer"] = FreeEnforcer(r)

    await app.bot.set_my_commands([
        BotCommand("start", "Greet and check bot status"),
        BotCommand("help", "List available commands"),
        BotCommand("overview", "Show overview"),
        BotCommand("earnings", "Show earnings"),
        BotCommand("sentiment", "Perform Sentimental Analysis"),
        BotCommand("research", "Run web research agent"),
    ])

async def post_shutdown(app: Application):
    r: redis.Redis = app.bot_data.get("redis")
    if r:
        await r.aclose()

