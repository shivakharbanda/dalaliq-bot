import logging
import aiohttp
from datetime import datetime, date, timedelta
from typing import Optional, Dict, Any, List
from urllib.parse import quote_plus

from zoneinfo import ZoneInfo

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

from src.utils.constants import CONSTANTS
from .bot_utils import _send_long
import telegramify_markdown

logger = logging.getLogger(__name__)

SENTIMENT_BASE_URL = CONSTANTS.SENTIMENT_API_BASE

# tiny in-proc cache to avoid re-paying for the same day
_CACHE: Dict[str, Dict[str, Any]] = {}
_CACHE_TTL_SECS = 300  # 5 min


# --------- time helpers ---------
def _today_str() -> str:
    """YYYY-MM-DD for 'today' in IST."""
    return datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()


def _tomorrow_str() -> str:
    """YYYY-MM-DD for 'tomorrow' in IST."""
    return (datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)).isoformat()


def _cache_key(stock: str, start_date: str, end_date: str, limit: int) -> str:
    return f"{stock.lower()}|{start_date}|{end_date}|{limit}"


def _is_generic_stock(s: Optional[str]) -> bool:
    return (s or "").strip().lower() == "indian stock market"


# --------- http fetch ---------
async def _fetch_sentiment(
    stock: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 10,
) -> Optional[dict]:
    """
    Calls /news/api/v1/stock-sentiment/ with defaults:
      - stock: "indian stock market" when not provided
      - start: today (IST), end: tomorrow (IST)
      - limit: clamped to [1, 50]
    Retries with generous timeouts to tolerate cold starts.
    """
    import asyncio
    import socket
    from aiohttp import ClientSession, ClientTimeout, TCPConnector, ClientError

    stock = (stock or "indian stock market").strip()
    start_date = start_date or _today_str()
    end_date = end_date or _tomorrow_str()
    limit = max(1, min(50, int(limit)))

    ck = _cache_key(stock, start_date, end_date, limit)
    cval = _CACHE.get(ck)
    if cval and (datetime.now() - cval["_ts"]).total_seconds() < _CACHE_TTL_SECS:
        return cval["data"]

    url = f"{SENTIMENT_BASE_URL.rstrip('/')}/news/api/v1/stock-sentiment/"
    params = {
        "stock": stock,
        "start_date": start_date,
        "end_date": end_date,
        "limit": str(limit),
    }

    timeout = ClientTimeout(total=75, connect=20, sock_connect=20, sock_read=55)
    connector = TCPConnector(family=socket.AF_INET, ttl_dns_cache=300, limit=16)
    headers = {"Accept": "application/json", "User-Agent": "DalalIQBot/1.0 (+telegram-bot)"}
    backoffs = (0.0, 1.5, 3.5)

    for attempt, delay in enumerate(backoffs, start=1):
        if delay:
            await asyncio.sleep(delay)
        try:
            async with ClientSession(timeout=timeout, connector=connector, headers=headers) as sess:
                async with sess.get(url, params=params) as resp:
                    if 500 <= resp.status < 600:
                        body = await resp.text()
                        logger.warning("Sentiment API 5xx (attempt %d): %s %s",
                                       attempt, resp.status, body[:200])
                        if attempt < len(backoffs):
                            continue
                        return None

                    if resp.status != 200:
                        body = await resp.text()
                        logger.error("Sentiment API %s: %s", resp.status, body[:500])
                        return None

                    try:
                        data = await resp.json()
                    except Exception:
                        body = await resp.text()
                        logger.error("Sentiment API JSON decode failed (attempt %d). Body head: %s",
                                     attempt, body[:300])
                        return None

                    _CACHE[ck] = {"_ts": datetime.now(), "data": data}
                    return data

        except asyncio.TimeoutError:
            logger.warning("Sentiment API timeout (attempt %d/%d)", attempt, len(backoffs))
            if attempt == len(backoffs):
                return None
        except ClientError as e:
            logger.warning("Sentiment API client error %s (attempt %d/%d)",
                           e.__class__.__name__, attempt, len(backoffs))
            if attempt == len(backoffs):
                return None
        except Exception:
            logger.exception("Sentiment API unexpected error")
            return None

    return None


# --------- formatting ---------
def _fmt_summary(payload: dict) -> str:
    proc = payload.get("processing_info", {}) or {}
    summ = payload.get("sentiment_summary", {}) or {}
    dist = summ.get("sentiment_distribution", {}) or {}
    w = summ.get("weighted_sentiment_by_relevance", {}) or {}

    target = (summ.get("target_stock") or proc.get("target_stock") or "Market").replace("%20", " ")
    drange = proc.get("date_range") or _today_str()
    total = summ.get("total_articles_analyzed") or proc.get("total_articles") or 0

    pos = float(w.get("positive", 0.0))
    neg = float(w.get("negative", 0.0))
    tilt = "📉 Bearish tilt" if (neg - pos) > 0.10 else ("📈 Bullish tilt" if (pos - neg) > 0.10 else "⚖️ Mixed/Neutral")

    return (
        f"📰 **News Sentiment — {target}**\n"
        f"📅 **Range:** {drange}  \n"
        f"🧾 **Articles analyzed:** {total}\n\n"
        f"**Distribution (count):**  \n"
        f"• Positive: {dist.get('positive', 0)}  \n"
        f"• Neutral:  {dist.get('neutral', 0)}  \n"
        f"• Negative: {dist.get('negative', 0)}\n\n"
        f"**Weighted by relevance (0–1):**  \n"
        f"• Positive: {pos:.2f}  \n"
        f"• Neutral:  {float(w.get('neutral', 0)):.2f}  \n"
        f"• Negative: {neg:.2f}\n\n"
        f"{tilt}\n\n"
        f"_Use **Headlines** for links or **Summaries** for key points. Run **Overview** to get a full thesis._"
    )


def _fmt_headlines(payload: dict, max_items: int = 8) -> str:
    arts = (payload.get("articles") or [])[:max_items]
    if not arts:
        return "No articles available for today."

    lines = ["🗞️ **Top Headlines (today)**\n"]
    for idx, a in enumerate(arts, 1):
        pc = a.get("processed_content") or {}
        title = pc.get("catchy_headline") or a.get("original_clean_title") or "Untitled"
        url = a.get("url", "")
        overall = (a.get("sentiment_analysis") or {}).get("overall") or {}
        sent = (overall.get("sentiment") or "neutral").title()
        conf = overall.get("confidence", 0.0)
        lines.append(f"{idx}. [{title}]({url}) — *{sent}* ({conf:.2f})")
    return "\n".join(lines)


def _sorted_articles(payload: dict) -> List[dict]:
    arts = payload.get("articles") or []
    return sorted(
        arts,
        key=lambda a: (a.get("processed_content") or {}).get("relevance_score", 0),
        reverse=True,
    )


def _fmt_summaries(payload: dict, max_items: int = 6) -> str:
    arts = _sorted_articles(payload)[:max_items]
    if not arts:
        return "No articles available for today."

    blocks = ["🧾 **Article Summaries (today)**\n"]
    for idx, a in enumerate(arts, 1):
        pc = a.get("processed_content") or {}
        title = pc.get("catchy_headline") or a.get("original_clean_title") or "Untitled"
        url = a.get("url", "")
        overall = (a.get("sentiment_analysis") or {}).get("overall") or {}
        sent = (overall.get("sentiment") or "neutral").title()
        conf = overall.get("confidence", 0.0)

        summary = (pc.get("summary") or "").strip()
        kps = (pc.get("key_points") or [])[:3]

        block = [f"**{idx}. [{title}]({url})** — *{sent}* ({conf:.2f})"]
        if summary:
            block.append(f"_Summary:_ {summary}")
        if kps:
            block.append("**Key points:**")
            for kp in kps:
                block.append(f"• {kp}")
        blocks.append("\n".join(block))

    return "\n\n".join(blocks)


# --------- chunked sender for callbacks ---------
async def _send_long_cb(q, text: str) -> None:
    """
    Chunk and send long text as replies to the callback's message.
    Mirrors your _send_long behavior but for callback context.
    """
    if not text:
        await q.message.reply_text("No content to display.")
        return

    boxs = await telegramify_markdown.telegramify(
        content=text,
        latex_escape=True,
        normalize_whitespace=True,
        max_word_count=4090
    )
    for item in boxs:
        await q.message.reply_markdown_v2(item.content)


# ========== PUBLIC HANDLERS ==========

async def sentiment_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /sentiment [STOCK]
    Defaults: STOCK="indian stock market", dates=today only.
    """
    stock_arg = " ".join(context.args).strip() if context.args else None
    start = _today_str()
    end = _tomorrow_str()

    msg = await update.message.reply_text(
        f"📰 Fetching news sentiment for **{stock_arg or 'indian stock market'}** (today)...",
        parse_mode=ParseMode.MARKDOWN,
    )

    payload = await _fetch_sentiment(stock=stock_arg, start_date=start, end_date=end, limit=10)
    if not payload:
        await msg.edit_text("❌ Failed to fetch sentiment. Please try again.")
        return

    # store per-key payload and whether overview button should be shown
    stock_key_raw = (stock_arg or "indian stock market").strip()
    key = quote_plus(stock_key_raw)
    show_ovr = not _is_generic_stock(stock_key_raw)
    context.user_data[f"sent:{key}"] = payload
    context.user_data[f"sent:ovr:{key}"] = show_ovr

    text = _fmt_summary(payload)
    kb_row1 = [
        InlineKeyboardButton("🗞️ Headlines", callback_data=f"sent:arts:{key}"),
        InlineKeyboardButton("🧾 Summaries", callback_data=f"sent:sums:{key}"),
    ]
    kb_row2 = [
        InlineKeyboardButton("🔄 Refresh",  callback_data=f"sent:ref:{key}"),
    ]
    if show_ovr:
        kb_row2.insert(0, InlineKeyboardButton("📈 Overview", callback_data=f"sent:ovr:{key}"))

    await msg.edit_text(
        text,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup([kb_row1, kb_row2]),
        disable_web_page_preview=True,
    )


async def sentiment_on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handles callbacks that start with 'sent:' so we don't collide with other modules.
    Supported:
      sent:arts:<key>  -> headlines list (links)
      sent:sums:<key>  -> summaries + key points
      sent:ref:<key>   -> refresh summary
      sent:ovr:<key>   -> drop /overview command into chat (only for non-generic)
      sent:back:<key>  -> back to summary
    """
    q = update.callback_query
    await q.answer()

    data = q.data or ""
    try:
        _prefix, action, key = data.split(":", 3)
    except ValueError:
        await q.edit_message_text("Unsupported action.")
        return

    def _keyboard_for(key_: str) -> InlineKeyboardMarkup:
        show_ovr = bool(context.user_data.get(f"sent:ovr:{key_}", False))
        row1 = [
            InlineKeyboardButton("🗞️ Headlines", callback_data=f"sent:arts:{key_}"),
            InlineKeyboardButton("🧾 Summaries", callback_data=f"sent:sums:{key_}"),
        ]
        row2 = []
        if show_ovr:
            row2.append(InlineKeyboardButton("📈 Overview", callback_data=f"sent:ovr:{key_}"))
        row2.append(InlineKeyboardButton("🔄 Refresh", callback_data=f"sent:ref:{key_}"))
        return InlineKeyboardMarkup([row1, row2])

    async def _show_summary_from_payload(_payload: dict):
        await q.edit_message_text(
            _fmt_summary(_payload),
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=_keyboard_for(key),
            disable_web_page_preview=True,
        )

    if action in ("arts", "sums"):
        payload = context.user_data.get(f"sent:{key}")
        if not payload:
            await q.edit_message_text("No sentiment context. Run /sentiment again.")
            return

        text = _fmt_headlines(payload) if action == "arts" else _fmt_summaries(payload)

        # If the content is short, edit in-place; else, post chunks and keep a back nav.
        if len(text) <= 3800:
            kb = [[InlineKeyboardButton("← Back", callback_data=f"sent:back:{key}")]]
            await q.edit_message_text(
                text,
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=InlineKeyboardMarkup(kb),
                disable_web_page_preview=True,
            )
        else:
            # edit original to a tiny nav message, then drop chunks below
            await q.edit_message_text(
                "Posted the list below.  ",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("← Back", callback_data=f"sent:back:{key}")]]),
                disable_web_page_preview=True,
            )
            await _send_long_cb(q, text)
        return

    if action == "ovr":
        # only when non-generic; keyboard ensures this, but guard anyway
        if not context.user_data.get(f"sent:ovr:{key}", False):
            await q.answer("Overview is only available when a specific stock is provided.", show_alert=True)
            return
        stock = key.replace("+", " ")
        await context.bot.send_message(chat_id=q.message.chat_id, text=f"/overview {stock}")
        await q.answer("Command posted below — tap it to run.", show_alert=False)
        return

    if action == "ref":
        await q.edit_message_text("🔄 Refreshing sentiment...")
        stock = key.replace("+", " ")
        payload = await _fetch_sentiment(stock=stock, limit=10)
        if not payload:
            await q.edit_message_text("❌ Refresh failed. Please try again.")
            return
        context.user_data[f"sent:{key}"] = payload
        await _show_summary_from_payload(payload)
        return

    if action == "back":
        payload = context.user_data.get(f"sent:{key}")
        if not payload:
            await q.edit_message_text("No sentiment context. Run /sentiment again.")
            return
        await _show_summary_from_payload(payload)
        return

    await q.edit_message_text("Unsupported action.")
