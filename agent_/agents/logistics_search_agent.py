"""Agent for searching logistics startups."""

import time
import re
from typing import List, Tuple

from common.schemas import State, StartupItem
from common.clients import Tavily
from common.utils import (
    is_blocked,
    looks_like_company_page,
    normalize_company_name,
    domain,
    country_from_domain,
    segment_guess,
    text_snippet,
    is_investor_label,
    allow_weight,
)
from common.settings import NON_STARTUP_DOMAINS

def logistics_startup_search(state: State, tav: Tavily) -> State:
    """Searches for logistics startups based on search parameters."""
    params = state["params_search"]
    geo = params.get("geo", "KR+Global")
    limit = params.get("k", 30)
    must_exclude = params.get("must_exclude", [])

    exclude_clause = " ".join(f"-{term}" for term in must_exclude)
    base_queries = [
        f"물류 스타트업 site:thevc.kr {geo}",
        f"유통 스타트업 site:thevc.kr {geo}",
        f"logistics startup news {geo}",
        f"warehouse automation startup {geo}",
        f"last mile logistics startup {geo}",
    ]
    queries = [f"{query} {exclude_clause}" for query in base_queries] if exclude_clause else base_queries

    candidates: List[StartupItem] = []
    for query in queries:
        try:
            hits = tav.search(query, k=8)
        except Exception:
            continue
        for hit in hits:
            url = hit.get("url", "")
            title = hit.get("title", "") or ""
            snippet = hit.get("snippet", "") or ""
            if not url or is_blocked(url):
                continue
            if not looks_like_company_page(title, snippet):
                continue
            name = normalize_company_name(re.sub(r"\s*\|.*| - .*", "", title))
            item: StartupItem = {
                "name": name or "Unknown",
                "url": url,
                "domain": domain(url),
                "country": country_from_domain(url),
                "segment": segment_guess(title, snippet),
                "source": domain(url),
                "snippet": text_snippet(snippet, 120),
                "summary": "",
            }
            if item["domain"] in NON_STARTUP_DOMAINS or is_investor_label(item["name"]):
                continue
            candidates.append(item)
        time.sleep(0.03)

    seen: set[Tuple[str, str]] = set()
    deduped: List[StartupItem] = []
    for item in candidates:
        key = (item["name"].lower(), item["domain"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)

    deduped.sort(key=lambda it: allow_weight(it["url"]), reverse=True)
    state["logistics_candidates"] = deduped[:limit]
    return state