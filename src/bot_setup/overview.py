import logging
from telegram import Update
from telegram.ext import ContextTypes

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

from utils.free_enforcer import FreeEnforcer

from researcher.overview import overview_analysis
from .utils import _uid, _parse_overview_args, _send_long


async def overview(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = _uid(update)
    # 1) Parse arguments BEFORE rate/ quota so we don't charge on bad usage
    name, symbol = _parse_overview_args(update.message.text or "")
    if not name:
        await update.message.reply_text("Usage: /overview <company name> [SYMBOL]")
        return

    # 2) Rate-limit + quota (free users)
    enf: FreeEnforcer = context.application.bot_data["enforcer"]
    ok, msg = await enf.allow(user_id, "overview")
    logging.info("User %s /overview allow=%s", user_id, ok)
    if not ok:
        await update.message.reply_text(msg)
        return

    # 3) Run minimal researcher overview
    res = await overview_analysis(name=name, symbol=symbol, retriever="exa")
    if not res.get("success"):
        await update.message.reply_text(f"Overview failed: {res.get('error', 'unknown error')}")
        return

    # 4) Send report (chunked if long)
    await _send_long(update, res["report"])
