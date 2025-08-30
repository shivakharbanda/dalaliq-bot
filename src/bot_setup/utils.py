import logging
from telegram import Update
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

from typing import Optional

import telegramify_markdown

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