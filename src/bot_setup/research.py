# src/bot_setup/research.py
import logging
from typing import Dict, Any, List

from telegram import Update
from telegram.ext import ContextTypes

from langgraph_sdk import get_client

from src.utils.constants import CONSTANTS
from .bot_utils import _uid, _send_long

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

# Use your config only (no env fallback)
LANGGRAPH_URL = CONSTANTS.LANGGRAPH_URL
ASSISTANT_NAME = "agent"

# Default tuning
DEFAULT_INITIAL_SEARCH_QUERY_COUNT = 3
DEFAULT_MAX_RESEARCH_LOOPS = 3
DEFAULT_REASONING_MODEL = "gemini-2.5-flash"


def _build_input(question: str) -> Dict[str, Any]:
    return {
        "messages": [{"type": "human", "content": question, "id": "tg"}],
        "initial_search_query_count": DEFAULT_INITIAL_SEARCH_QUERY_COUNT,
        "max_research_loops": DEFAULT_MAX_RESEARCH_LOOPS,
        "reasoning_model": DEFAULT_REASONING_MODEL,
    }


def _unique_sources(sources: List[Dict[str, Any]], max_items: int = 5) -> List[str]:
    out, seen = [], set()
    for s in sources or []:
        url = (s.get("value") or "").strip()
        if url and url not in seen:
            out.append(url)
            seen.add(url)
            if len(out) >= max_items:
                break
    return out


async def research(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    /research <question>
    Streams from LangGraph and posts final answer + top sources using your markdown-safe chunk sender.
    """
    user_id = _uid(update)
    question = " ".join(context.args).strip() if context.args else ""
    if not question:
        await update.message.reply_text(
            "Usage: /research <question>\nExample: /research Who won Euro 2024 and who was the top scorer?"
        )
        return

    # Optional quota/rate-limit if enforcer is mounted (parity with other commands)
    enf = context.application.bot_data.get("enforcer")
    if enf is not None:
        ok, msg = await enf.allow(user_id, "research")
        if not ok:
            await update.message.reply_text(msg or "Rate limit exceeded.")
            return

    logger.info("User %s invoked /research; q=%r", user_id, question)

    # Initial progress (plain text to avoid extra escaping)
    progress = await update.message.reply_text("Starting research...\nStep 1: Preparing input")

    try:
        client = get_client(url=LANGGRAPH_URL)
    except Exception:
        logger.exception("LangGraph client initialization failed")
        await progress.edit_text("Failed to initialize research client.")
        return

    input_data = _build_input(question)

    current_state: Dict[str, Any] = {}
    prev_ai_count = 0
    posted_run_id = False

    async def set_progress(lines: List[str]) -> None:
        try:
            await progress.edit_text("\n".join(lines), disable_web_page_preview=True)
        except Exception:
            # Swallow edit races / throttling; progress is best-effort
            pass

    def _lst(state: Dict[str, Any], key: str) -> List[Any]:
        v = state.get(key)
        return v if isinstance(v, list) else []

    try:
        await set_progress(["Starting research...", "Step 1: Preparing input"])

        async for chunk in client.runs.stream(
            None,  # threadless run
            ASSISTANT_NAME,
            input=input_data,
            stream_mode="values",
        ):
            if chunk.event == "metadata":
                run_id = chunk.data.get("run_id", "unknown")
                if not posted_run_id:
                    await set_progress(
                        ["Starting research...", f"Run ID: {run_id}", "Step 2: Generating search queries"]
                    )
                    posted_run_id = True

            elif chunk.event == "values" and chunk.data:
                prev_state = current_state
                current_state = chunk.data

                # Queries stage
                prev_q = _lst(prev_state, "search_query")
                curr_q = _lst(current_state, "search_query")
                if len(curr_q) > len(prev_q):
                    await set_progress(
                        [
                            "Starting research...",
                            "Step 2: Generating search queries",
                            "Step 3: Web research",
                        ]
                    )

                # Research stage
                prev_r = _lst(prev_state, "web_research_result")
                curr_r = _lst(current_state, "web_research_result")
                if len(curr_r) > len(prev_r):
                    await set_progress(
                        [
                            "Starting research...",
                            "Step 3: Web research",
                            "Step 4: Analysis and drafting",
                        ]
                    )

                # Finalization
                msgs = _lst(current_state, "messages")
                ai_msgs = [m for m in msgs if isinstance(m, dict) and m.get("type") == "ai"]
                if len(ai_msgs) > prev_ai_count:
                    prev_ai_count = len(ai_msgs)
                    await set_progress(
                        ["Starting research...", "Step 4: Analysis and drafting", "Composing final response"]
                    )

                    final_content = ai_msgs[-1].get("content", "") if ai_msgs else ""
                    if final_content:
                        # Final answer (chunked + Markdown V2 safe via your helper)
                        await _send_long(update, final_content)

                        # Sources (simple list; also routed through your markdown-safe sender)
                        sources = _unique_sources(_lst(current_state, "sources_gathered"), max_items=5)
                        if sources:
                            src_text = "Sources:\n" + "\n".join(f"- {u}" for u in sources)
                            await _send_long(update, src_text)

                        await set_progress(["Research complete. Final answer posted below."])

    except Exception:
        logger.exception("Research streaming failed")
        await progress.edit_text("Research failed due to an internal error.")
