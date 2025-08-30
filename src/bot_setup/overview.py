# src/bot_setup/overview.py

import logging
from typing import Optional, List

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from utils.free_enforcer import FreeEnforcer
from utils.constants import CONSTANTS

from researcher.overview import overview_analysis
from fund_manager.fund_manager import FundManagerAI

from .bot_utils import (
    _uid,
    _parse_overview_args,
    _send_md_with_keyboard_update,
    _send_md_with_keyboard_chat,
    _send_long_with_keyboard_to_chat
)

import json

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

fund_ai = FundManagerAI()


def _norm_symbol(s: str) -> str:
    return (s or "").upper().replace(" ", "")


def _raw_key(symbol: str, analysis: str = "overview", retriever: str = "exa") -> str:
    sym = _norm_symbol(symbol)
    return f"{CONSTANTS.KEY_PREFIX}:raw:{analysis}:{sym}:{retriever}"


async def cache_raw_analysis(
    context: ContextTypes.DEFAULT_TYPE, symbol: str, payload: dict, ttl: int = 3600
) -> None:
    r = context.application.bot_data["redis"]
    await r.set(_raw_key(symbol), json.dumps(payload), ex=ttl)


async def load_raw_analysis(
    context: ContextTypes.DEFAULT_TYPE, symbol: str
) -> Optional[dict]:
    r = context.application.bot_data["redis"]
    raw = await r.get(_raw_key(symbol))
    return json.loads(raw) if raw else None


def _build_overview_summary(
    company: str, symbol: str, report: str, max_excerpt: int = 1000
) -> str:
    excerpt = report[:max_excerpt] + ("..." if len(report) > max_excerpt else "")
    return (
        f"{company} ({symbol})\n\n"
        f"Summary:\n{excerpt}\n\n"
        f"Use the buttons below for the full report or sources."
    )


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    data = q.data or ""
    parts = data.split(":", 2)  # expected: ov:<action>:<symbol>
    if len(parts) != 3 or parts[0] != "ov":
        await q.edit_message_text("Unsupported action.")
        return

    action, symbol = parts[1], _norm_symbol(parts[2])
    cached = await load_raw_analysis(context, symbol)
    if not cached:
        await q.edit_message_text("No cached analysis found. Please run /overview again.")
        return

    chat_id = q.message.chat_id

    if action == "full":
        try:
            await q.edit_message_text(
                f"Sending full report for {cached['company']} ({cached['symbol']}) ..."
            )
        except Exception:
            pass

        keyboard = [[
            InlineKeyboardButton("Full Report", callback_data=f"ov:full:{cached['symbol']}"),
            InlineKeyboardButton("Sources", callback_data=f"ov:sources:{cached['symbol']}")
        ]]

        # Send the RAW report; keyboard on LAST chunk. Do NOT re-send a summary.
        await _send_long_with_keyboard_to_chat(
            context,
            chat_id,
            cached["report"],
            reply_markup=InlineKeyboardMarkup(keyboard),
            disable_web_page_preview=True,
        )
        return

    elif action == "sources":
        retr = cached.get("retriever", "unknown").upper()
        txt = (
            f"Sources for {cached['company']} ({cached['symbol']})\n\n"
            f"Retriever: {retr}\n"
            f"Note: Detailed citations are contained within the report text."
        )
        keyboard = [
            [InlineKeyboardButton("Full Report", callback_data=f"ov:full:{cached['symbol']}")]
        ]
        await _send_md_with_keyboard_chat(
            context,
            chat_id,
            txt,
            reply_markup=InlineKeyboardMarkup(keyboard),
            disable_web_page_preview=True,
        )
    else:
        await q.edit_message_text("Unsupported action.")


async def overview(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = _uid(update)

    # Parse arguments before quota/rate checks
    name, symbol = _parse_overview_args(update.message.text or "")
    if not name:
        await update.message.reply_text("Usage: /overview <company name> [SYMBOL]")
        return

    # Rate-limit + quota
    enf: FreeEnforcer = context.application.bot_data["enforcer"]
    ok, msg = await enf.allow(user_id, "overview")
    logging.info("User %s /overview allow=%s", user_id, ok)
    if not ok:
        await update.message.reply_text(msg)
        return

    # Try shared cache
    cached = await load_raw_analysis(context, symbol or name)
    if cached is None:
        res = await overview_analysis(name=name, symbol=symbol, retriever="exa")
        if not res.get("success"):
            await update.message.reply_text(
                f"Overview failed: {res.get('error', 'unknown error')}"
            )
            return
        cached = {
            "company": res["company"],
            "symbol": res["symbol"],
            "report": res["report"],
            "analysis": "overview",
            "retriever": "exa",
        }
        await cache_raw_analysis(context, cached["symbol"], cached, ttl=3600)

    # Per-user AI summary built on top of shared RAW
    user_query = f"Analyze {cached['company']} ({cached['symbol']}) overview"
    ai_summary = await fund_ai.generate_response(
        user_id=str(user_id),
        user_query=user_query,
        technical_analysis=cached,
        metadata={"analysis_type": "overview", "retriever": cached.get("retriever", "exa")},
    )

    # Send summary with inline buttons; keyboard on LAST chunk
    keyboard = [
        [
            InlineKeyboardButton("Full Report", callback_data=f"ov:full:{cached['symbol']}"),
            InlineKeyboardButton("Sources", callback_data=f"ov:sources:{cached['symbol']}"),
        ]
    ]
    await _send_md_with_keyboard_update(
        update,
        ai_summary,
        reply_markup=InlineKeyboardMarkup(keyboard),
        disable_web_page_preview=True,
    )
