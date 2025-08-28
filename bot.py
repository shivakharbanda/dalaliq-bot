import logging
import difflib
from telegram import Update, BotCommand
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters
from constants import CONSTANTS

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

BOT_TOKEN = CONSTANTS.BOT_TOKEN
VALID_COMMANDS = ["start", "help", "overview", "earnings"]

def _uid(update: Update) -> int:
    # Message-based updates (our handlers) always have update.message
    return update.message.from_user.id  # unique Telegram user ID

def _uname(update: Update) -> str:
    u = update.message.from_user
    return u.username or f"{u.first_name} {u.last_name or ''}".strip()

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
    logging.info("User %s (%s) invoked /overview", _uid(update), _uname(update))
    await update.message.reply_text("Overview: not configured yet.")

async def earnings(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    logging.info("User %s (%s) invoked /earnings", _uid(update), _uname(update))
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

async def post_init(app):
    await app.bot.set_my_commands([
        BotCommand("start", "Greet and check bot status"),
        BotCommand("help", "List available commands"),
        BotCommand("overview", "Show overview"),
        BotCommand("earnings", "Show earnings"),
    ])

def main() -> None:
    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("overview", overview))
    app.add_handler(CommandHandler("earnings", earnings))
    app.add_handler(MessageHandler(filters.COMMAND, unknown_command))  # must be last
    app.run_polling()

if __name__ == "__main__":
    main()
