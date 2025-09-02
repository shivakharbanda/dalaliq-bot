import logging
from telegram import Update
from telegram.ext import ContextTypes

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

from src.utils.free_enforcer import FreeEnforcer

from src.researcher.overview import overview_analysis
from .bot_utils import _uid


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

