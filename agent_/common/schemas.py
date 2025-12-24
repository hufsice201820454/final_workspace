"""Data schemas for the logistics startup discovery pipeline."""

from typing import List, TypedDict

class SearchParams(TypedDict, total=False):
    """Parameters for the search agent."""
    geo: str
    k: int
    must_exclude: List[str]

class AIFilterParams(TypedDict, total=False):
    """Parameters for the AI filter agent."""
    ai_keywords: List[str]
    require_evidence: bool
    max_ai_candidates: int

class StartupItem(TypedDict, total=False):
    """Represents a single startup candidate."""
    name: str
    url: str
    domain: str
    country: str
    segment: str
    source: str
    snippet: str
    summary: str

class State(TypedDict, total=False):
    """The state of the LangGraph pipeline."""
    params_search: SearchParams
    params_filter: AIFilterParams
    logistics_candidates: List[StartupItem]
    ai_candidates: List[StartupItem]
