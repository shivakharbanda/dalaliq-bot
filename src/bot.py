import logging
import difflib
from telegram import Update, BotCommand
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters
from utils.constants import CONSTANTS

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

BOT_TOKEN = CONSTANTS.BOT_TOKEN
VALID_COMMANDS = ["start", "help", "overview", "earnings"]

import redis.asyncio as redis
from utils.free_enforcer import FreeEnforcer

# ---------- Helpers ----------

def _uid(update: Update) -> int:
    return update.message.from_user.id

def _uname(update: Update) -> str:
    u = update.message.from_user
    return u.username or f"{u.first_name} {u.last_name or ''}".strip()

# ---------- Handlers ----------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    logging.info("User %s (%s) invoked /start", _uid(update), _uname(update))
    await update.message.reply_text("Hi! Use /help to see available commands.")

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    logging.info("User %s (%s) invoked /help", _uid(update), _uname(update))
    await update.message.reply_text(
        "Available commands:\n"
        "/start - greet\n"
        "/help - show this message\n"
        "/overview - show overview\n"
        "/earnings - show earnings"
    )

async def overview(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = _uid(update)
    enf: FreeEnforcer = context.application.bot_data["enforcer"]
    ok, msg = await enf.allow(user_id, "overview")
    logging.info("User %s /overview allow=%s", user_id, ok)
    if not ok:
        await update.message.reply_text(msg)
        return
    # Business logic stub
    await update.message.reply_text("Overview: not configured yet.")

async def earnings(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = _uid(update)
    enf: FreeEnforcer = context.application.bot_data["enforcer"]
    ok, msg = await enf.allow(user_id, "earnings")
    logging.info("User %s /earnings allow=%s", user_id, ok)
    if not ok:
        await update.message.reply_text(msg)
        return
    # Business logic stub
    await update.message.reply_text("Earnings: not configured yet.")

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
    ])

async def post_shutdown(app: Application):
    r: redis.Redis = app.bot_data.get("redis")
    if r:
        await r.aclose()

def main() -> None:
    app = Application.builder().token(CONSTANTS.BOT_TOKEN).post_init(post_init).post_shutdown(post_shutdown).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("overview", overview))
    app.add_handler(CommandHandler("earnings", earnings))
    app.add_handler(MessageHandler(filters.COMMAND, unknown_command))  # must be last
    app.run_polling()

if __name__ == "__main__":
    main()