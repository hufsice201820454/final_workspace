# state.py
from typing import List, Dict, Optional, Literal, Any
from pydantic import BaseModel, Field

class SourceDoc(BaseModel):
    url: Optional[str] = None
    title: Optional[str] = None
    doc_type: Optional[str] = None  # industry_report | filing | news | profile
    content: Optional[str] = None
    meta: Dict[str, Any] = Field(default_factory=dict)

class MarketMetrics(BaseModel):
    cagr_5y: Optional[float] = None
    size_t0: Optional[float] = None
    size_t5: Optional[float] = None
    notes: str = ""

class CompanyGrowth(BaseModel):
    yoy_growth: Optional[float] = None
    users_growth: Optional[float] = None
    revenue_growth_yr: Dict[str, float] = Field(default_factory=dict)
    est_market_share: Optional[float] = None
    notes: str = ""

class MarketScore(BaseModel):
    bessemer: Dict[str, str] = Field(default_factory=dict)  # YES/NO/PARTIAL
    scorecard_weights: Dict[str, float] = Field(default_factory=lambda: {
        "founder": 0.30, "market": 0.25, "product": 0.15, "moat": 0.10, "traction": 0.10, "deal": 0.10
    })
    score_breakdown: Dict[str, float] = Field(default_factory=dict)  # 0~100
    total_score: float = 0.0
    verdict: Literal["투자 유망","보류","회피"] = "보류"
    rationale: str = ""

class CompetitorItem(BaseModel):
    name: str
    url: Optional[str] = None
    segment: Optional[str] = None
    features: List[str] = Field(default_factory=list)
    traction_signals: List[str] = Field(default_factory=list)
    tech_signals: List[str] = Field(default_factory=list)

class CompetitorDiff(BaseModel):
    target_vs_competitor: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    moat_summary: str = ""
    risk_summary: str = ""
    verdict: Literal["우위","비슷","열위"] = "비슷"

class EvalState(BaseModel):
    target_company: str
    domain: Literal["유통","물류"]
    inputs: Dict[str, Any] = Field(default_factory=dict)

    industry_docs: List[SourceDoc] = Field(default_factory=list)
    company_docs: List[SourceDoc] = Field(default_factory=list)
    competitor_docs: List[SourceDoc] = Field(default_factory=list)

    market_metrics: Optional[MarketMetrics] = None
    company_growth: Optional[CompanyGrowth] = None
    market_score: Optional[float] = None  

    market_summary: Optional[str] = None
    competitors: List[CompetitorItem] = Field(default_factory=list)
    competitor_diff: Optional[str] = None  

    search_snippets: List[Dict[str, Any]] = Field(default_factory=list)

