"""Agent for filtering startups based on AI criteria."""

import json
import time
from typing import List

from common.schemas import State, StartupItem
from common.clients import Tavily, OAI
from common.utils import (
    text_snippet,
    normalize_company_name,
    is_generic_label,
    is_investor_label,
    extract_primary_name,
)
from common.settings import AI_HINTS
from prompts.ai_analyst import AI_ANALYST_PROMPT

def ai_filter_agent(state: State, tav: Tavily, oai: OAI) -> State:
    """Filters logistics startups to find those using AI."""
    params = state["params_filter"]
    require_evidence = params.get("require_evidence", True)
    max_ai = params.get("max_ai_candidates", 5)
    ai_kw = set(keyword.lower() for keyword in (params.get("ai_keywords") or AI_HINTS))

    candidates = state.get("logistics_candidates", [])
    if not candidates:
        state["ai_candidates"] = []
        return state

    eval_pool = candidates[: max(15, max_ai * 2)]
    try:
        extracted = tav.extract([item["url"] for item in eval_pool])
    except Exception:
        extracted = {}

    ai_list: List[StartupItem] = []
    for item in eval_pool:
        if len(ai_list) >= max_ai:
            break

        url = item["url"]
        base_text = extracted.get(url, "")
        combined = " ".join(part for part in [item.get("snippet", ""), base_text] if part).strip()
        combined_lower = combined.lower()
        if require_evidence and combined and not any(keyword in combined_lower for keyword in ai_kw):
            continue

        payload = json.dumps(
            {
                "company_name": item["name"],
                "url": url,
                "snippet": text_snippet(combined, 220),
            },
            ensure_ascii=False,
        )
        try:
            result = oai.json_chat(AI_ANALYST_PROMPT, payload, temperature=0)
        except Exception:
            continue

        if result.get("include") is not True:
            continue
        if result.get("is_ai") is not True:
            continue

        canonical = normalize_company_name(result.get("company_name", ""), item["name"])
        if is_generic_label(canonical) or is_investor_label(canonical):
            fallback = extract_primary_name(result.get("summary", "") or result.get("tech_highlight", "") or combined)
            if not fallback or is_generic_label(fallback) or is_investor_label(fallback):
                fallback = extract_primary_name(item.get("snippet", ""))
            if fallback:
                canonical = fallback
            else:
                continue

        item["name"] = canonical
        item["country"] = result.get("country") or item["country"]
        item["segment"] = result.get("segment") or item["segment"]
        summary = result.get("summary") or result.get("tech_highlight") or item.get("snippet", "")
        item["summary"] = text_snippet(summary, 90)
        item["source"] = result.get("source_url") or item["source"]
        ai_list.append(item)
        time.sleep(0.02)

    if len(ai_list) < max_ai:
        seen_names = {entry["name"] for entry in ai_list}
        for item in candidates:
            if len(ai_list) >= max_ai:
                break
            if item["name"] in seen_names:
                continue
            if is_generic_label(item["name"]) or is_investor_label(item["name"]):
                continue
            combined = " ".join(part for part in [item.get("snippet", ""), extracted.get(item["url"], "")] if part).lower()
            if not combined:
                continue
            if not any(keyword in combined for keyword in ai_kw):
                continue
            item_copy = item.copy()
            item_copy["summary"] = (
                text_snippet(item_copy.get("snippet", ""), 80)
                or "AI 활용 가능성이 언급된 물류/유통 스타트업입니다."
            )
            ai_list.append(item_copy)
            seen_names.add(item_copy["name"])

    state["ai_candidates"] = ai_list[:max_ai]
    return state
