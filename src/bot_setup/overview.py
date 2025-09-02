# src/bot_setup/overview.py

import logging
from typing import Optional, List
from datetime import datetime, timezone

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from src.utils.free_enforcer import FreeEnforcer
from src.utils.constants import CONSTANTS
from src.researcher.overview import overview_analysis
from src.fund_manager.fund_manager import FundManagerAI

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


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _followup_key() -> str:
    # context.user_data is already per-user; one key is enough
    return "followup_mode"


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
        return

    elif action == "followup":
        # Enter follow-up mode for this user
        context.user_data[_followup_key()] = {"symbol": symbol, "ts": _now_iso()}
        keyboard = [[InlineKeyboardButton("← Back to Analysis", callback_data=f"ov:back:{symbol}")]]
        prompt = (
            f"❓ **Ask me anything about {cached['company']} ({symbol})**\n\n"
            "Examples:\n"
            "• Should I buy/sell now?\n"
            "• Biggest risks near-term?\n"
            "• Compare with a peer\n"
            "• Price target / catalysts\n\n"
            "_Just type your question as a normal message._"
        )
        try:
            await q.edit_message_text(prompt, reply_markup=InlineKeyboardMarkup(keyboard), disable_web_page_preview=True)
        except Exception:
            # Some markdowns may fail to edit; just send a new message
            await _send_md_with_keyboard_chat(
                context, chat_id, prompt, reply_markup=InlineKeyboardMarkup(keyboard), disable_web_page_preview=True
            )
        return

    elif action == "back":
        # Exit follow-up mode and show the per-user AI summary again
        context.user_data.pop(_followup_key(), None)
        ai = context.user_data.get(f"ai_summary_{symbol}")
        if not ai:
            await q.edit_message_text("Summary not found. Please run /overview again.")
            return

        keyboard = [[
            InlineKeyboardButton("Full Report",   callback_data=f"ov:full:{symbol}"),
            InlineKeyboardButton("Sources",       callback_data=f"ov:sources:{symbol}")
        ],[
            InlineKeyboardButton("❓ Ask Follow-up", callback_data=f"ov:followup:{symbol}")
        ]]

        # Use chunk-safe sender so the keyboard sits on the last chunk
        await _send_md_with_keyboard_chat(
            context, chat_id, ai, reply_markup=InlineKeyboardMarkup(keyboard), disable_web_page_preview=True
        )
        return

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

    # Persist per-user context for follow-ups
    sym = cached["symbol"]
    context.user_data[f"analysis_{sym}"] = cached
    context.user_data[f"ai_summary_{sym}"] = ai_summary
    context.user_data.pop(_followup_key(), None)  # reset any stale follow-up

    # Send summary with inline buttons; keyboard on LAST chunk
    keyboard = [
        [
            InlineKeyboardButton("Full Report", callback_data=f"ov:full:{sym}"),
            InlineKeyboardButton("Sources",     callback_data=f"ov:sources:{sym}"),
        ],
        [
            InlineKeyboardButton("❓ Ask Follow-up", callback_data=f"ov:followup:{sym}")
        ]
    ]
    await _send_md_with_keyboard_update(
        update,
        ai_summary,
        reply_markup=InlineKeyboardMarkup(keyboard),
        disable_web_page_preview=True,
    )


# ---------- NEW: text handler for follow-up questions ----------

async def handle_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    If the user is in follow-up mode, answer their question using:
      - shared RAW analysis (from Redis or cached per-user copy)
      - previous AI summary (per-user)
    Otherwise: ignore (or send a gentle hint).
    """
    text = (update.message.text or "").strip()
    if not text or text.startswith("/"):
        return

    mode = context.user_data.get(_followup_key())
    if not mode:
        # Not in follow-up mode; you can choose to ignore or hint:
        # await update.message.reply_text("Use /overview <company> to start an analysis.")
        return

    # Check expiry (1 hour)
    try:
        started = datetime.fromisoformat(mode["ts"])
        if (datetime.now(timezone.utc) - started).total_seconds() > 3600:
            context.user_data.pop(_followup_key(), None)
            await update.message.reply_text("Follow-up session expired. Tap “Ask Follow-up” again.")
            return
    except Exception:
        # If parsing fails, clear mode
        context.user_data.pop(_followup_key(), None)
        await update.message.reply_text("Follow-up session reset. Tap “Ask Follow-up” again.")
        return

    symbol = _norm_symbol(mode.get("symbol", ""))
    if not symbol:
        context.user_data.pop(_followup_key(), None)
        await update.message.reply_text("Follow-up session invalid. Please run /overview again.")
        return

    # Load RAW + previous AI summary
    raw = context.user_data.get(f"analysis_{symbol}") or await load_raw_analysis(context, symbol)
    prev_ai = context.user_data.get(f"ai_summary_{symbol}")

    if not raw or not prev_ai:
        context.user_data.pop(_followup_key(), None)
        await update.message.reply_text("Context not found. Please run /overview again.")
        return

    # Enrich the technical_analysis for FundManagerAI with previous AI and a hint
    enriched = {
        **raw,
        "previous_ai_analysis": prev_ai,
        "followup_context": f"This is a follow-up question about {symbol}. The user already received a detailed analysis."
    }
    metadata = {
        "interaction_type": "followup_question",
        "stock_symbol": symbol,
        "has_technical_analysis": True,
        "has_previous_context": True
    }

    # Call the fund manager
    ai_answer = await fund_ai.generate_response(
        user_id=str(_uid(update)),
        user_query=text,
        technical_analysis=enriched,
        metadata=metadata
    )

    # Reply with back button (and optional quick links)
    keyboard = [[InlineKeyboardButton("← Back to Analysis", callback_data=f"ov:back:{symbol}")]]
    await _send_md_with_keyboard_update(
        update,
        ai_answer,
        reply_markup=InlineKeyboardMarkup(keyboard),
        disable_web_page_preview=True,
    )
