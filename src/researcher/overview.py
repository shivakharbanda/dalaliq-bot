# researcher/overview.py
from typing import Dict, Optional
from gpt_researcher import GPTResearcher




async def overview_analysis(name: str, symbol: Optional[str] = None, retriever: str = "exa") -> Dict:
    """
    Minimal one-shot overview:
    - Runs GPTResearcher once and returns the report text.
    - No user/session state, no logging, no env mutations.

    Returns:
        {"success": True, "report": str, "company": str, "symbol": str}
        or {"success": False, "error": str}
    """
    sym = (symbol or name).upper().replace(" ", "")
    query = (
        f"Provide a concise investment overview of {name} ({sym}). "
        f"Cover current market data, last 30 days key developments, latest quarterly financials, "
        f"valuation snapshot vs peers, and top risks. Cite sources with dates.\n\n"
    )

    try:
        researcher = GPTResearcher(
            query=query, 
            report_type="research_report",
            config_path="src/researcher/research_config.json"
        )
        researcher.retriever = retriever
        await researcher.conduct_research()
        report = await researcher.write_report()
        return {"success": True, "report": report, "company": name, "symbol": sym}
    except Exception as e:
        return {"success": False, "error": str(e)}
