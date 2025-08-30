import logging
from telegram import Update, InlineKeyboardMarkup, Message
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

from typing import Optional, List

import telegramify_markdown
import json

from telegram.ext import ContextTypes
from telegram.constants import ParseMode


async def _send_long_to_chat(context: ContextTypes.DEFAULT_TYPE, chat_id: int, text: str) -> None:
    if not text:
        await context.bot.send_message(chat_id=chat_id, text="No content to display.")
        return
    boxes = await telegramify_markdown.telegramify(
        content=text,
        latex_escape=True,
        normalize_whitespace=True,
        max_word_count=4090
    )
    for item in boxes:
        await context.bot.send_message(chat_id=chat_id, text=item.content, parse_mode=ParseMode.MARKDOWN_V2)


async def _send_long(update: Update, text: str) -> None:
    """Telegram hard limit ~4096 chars. Send in chunks safely."""
    if not text or len(text) == 0:
        await update.message.reply_text("No content to display.")
        return

    boxs = await telegramify_markdown.telegramify(
        content=text,
        latex_escape=True,
        normalize_whitespace=True,
        max_word_count=4090  # The maximum number of words in a single message.
    )

    for item in boxs:
        await update.message.reply_markdown_v2(item.content)

async def _md_chunks(text: str) -> List[str]:
    """Split and escape Markdown V2 text into Telegram-safe chunks."""
    if not text or not text.strip():
        return []
    boxes = await telegramify_markdown.telegramify(
        content=text,
        latex_escape=True,
        normalize_whitespace=True,
        max_word_count=4090,
    )
    return [b.content for b in boxes] if boxes else []

async def _send_md_with_keyboard_update(
    update: Update,
    text: str,
    reply_markup: Optional[InlineKeyboardMarkup] = None,
    disable_web_page_preview: bool = True,
) -> List[Message]:
    """Send to the originating message's chat; keyboard on the LAST chunk."""
    parts = await _md_chunks(text)
    if not parts:
        msg = await update.message.reply_text("No content to display.")
        return [msg]

    sent: List[Message] = []
    last_idx = len(parts) - 1
    for i, part in enumerate(parts):
        kwargs = {"disable_web_page_preview": disable_web_page_preview}
        if i == last_idx and reply_markup is not None:
            kwargs["reply_markup"] = reply_markup
        sent.append(await update.message.reply_markdown_v2(part, **kwargs))
    return sent

async def _send_md_with_keyboard_chat(
    context,
    chat_id: int,
    text: str,
    reply_markup: Optional[InlineKeyboardMarkup] = None,
    disable_web_page_preview: bool = True,
) -> List[Message]:
    """Send to an arbitrary chat_id via context.bot; keyboard on the LAST chunk."""
    parts = await _md_chunks(text)
    if not parts:
        msg = await context.bot.send_message(chat_id=chat_id, text="No content to display.")
        return [msg]

    sent: List[Message] = []
    last_idx = len(parts) - 1
    for i, part in enumerate(parts):
        kwargs = {"disable_web_page_preview": disable_web_page_preview}
        if i == last_idx and reply_markup is not None:
            kwargs["reply_markup"] = reply_markup
        sent.append(
            await context.bot.send_message(
                chat_id=chat_id,
                text=part,
                parse_mode=ParseMode.MARKDOWN_V2,
                **kwargs,
            )
        )
    return sent


async def _send_long_with_keyboard_to_chat(
    context,
    chat_id: int,
    text: str,
    reply_markup: Optional[InlineKeyboardMarkup] = None,
    disable_web_page_preview: bool = True,
) -> List[Message]:
    """Send Markdown-V2 text split into safe chunks; attach keyboard on the LAST chunk."""
    if not text or not text.strip():
        msg = await context.bot.send_message(chat_id=chat_id, text="No content to display.")
        return [msg]

    boxes = await telegramify_markdown.telegramify(
        content=text,
        latex_escape=True,
        normalize_whitespace=True,
        max_word_count=4090,
    )
    if not boxes:
        msg = await context.bot.send_message(chat_id=chat_id, text="No content to display.")
        return [msg]

    sent: List[Message] = []
    last_idx = len(boxes) - 1
    for i, item in enumerate(boxes):
        kwargs = {"disable_web_page_preview": disable_web_page_preview}
        if i == last_idx and reply_markup is not None:
            kwargs["reply_markup"] = reply_markup
        sent.append(
            await context.bot.send_message(
                chat_id=chat_id,
                text=item.content,
                parse_mode=ParseMode.MARKDOWN_V2,
                **kwargs,
            )
        )
    return sent



# ---------- Helpers ----------

def _uid(update: Update) -> int:
    return update.message.from_user.id

def _uname(update: Update) -> str:
    u = update.message.from_user
    return u.username or f"{u.first_name} {u.last_name or ''}".strip()


def _parse_overview_args(text: str) -> tuple[str, Optional[str]]:
    """
    Parse '/overview <company name> [SYMBOL]'.
    Heuristic: if the last token looks like a ticker (A–Z, . up to 8 chars), treat it as symbol.
    """
    raw = text.split(maxsplit=1)
    remainder = raw[1] if len(raw) > 1 else ""
    tokens = remainder.split()
    if not tokens:
        return "", None

    if len(tokens) == 1:
        t = tokens[0]
        if t.isupper() and 1 <= len(t) <= 8:
            return t, t  # allow '/overview TCS' => name='TCS', symbol='TCS'
        return t, None

    last = tokens[-1]
    if last.replace(".", "").isupper() and 1 <= len(last) <= 8:
        name = " ".join(tokens[:-1])
        return name, last
    return " ".join(tokens), None