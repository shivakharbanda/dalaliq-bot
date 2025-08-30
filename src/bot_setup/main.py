import logging
from telegram.ext import (
    filters, Application, MessageHandler, 
    CommandHandler, CallbackQueryHandler, MessageHandler
)

from utils.constants import CONSTANTS

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

BOT_TOKEN = CONSTANTS.BOT_TOKEN

from .setup_cmds import start, help_cmd, unknown_command, post_init, post_shutdown

from .overview import overview, on_callback
from .earnings import earnings


def main() -> None:
    app = Application.builder().token(CONSTANTS.BOT_TOKEN).post_init(post_init).post_shutdown(post_shutdown).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("overview", overview))
    app.add_handler(CommandHandler("earnings", earnings))
    app.add_handler(MessageHandler(filters.COMMAND, unknown_command)) 
    app.add_handler(CallbackQueryHandler(on_callback)) 
    app.run_polling()
