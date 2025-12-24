from pathlib import Path

# Default system prompts (kept minimal; user can override via files)
MARKET_SYS_DEFAULT = "You are a venture market analyst. Be concise, numeric when possible."
COMP_SYS_DEFAULT = "You are a strategy consultant. Prefer structured, directly comparable output."
SCOUT_SYS_DEFAULT = "You are a startup scout. Extract name and raw tech description."
TECH_SYS_DEFAULT = "You are a technical analyst. Summarize technology clearly."
DECISION_SYS_DEFAULT = "You are an investment committee. Score 0-100 and verdict with rationale."

BASE = Path(__file__).resolve().parent.parent


def system_prompt(name: str, default_text: str) -> str:
    # allow overrides by placing files into merged_agent/prompts/*.system.md
    p = BASE / "prompts" / f"{name}.system.md"
    try:
        return p.read_text(encoding="utf-8") if p.exists() else default_text
    except Exception:
        return default_text


def config_text(name: str) -> str:
    p = BASE / "prompts" / f"{name}.config.md"
    try:
        return p.read_text(encoding="utf-8") if p.exists() else ""
    except Exception:
        return ""

