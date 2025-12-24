# agents/prompts.py (요지)
BESS_QS = [
 "이 시장은 얼마나 큰가?",
 "제품이 실문제를 해결하는가?",
 "고객의 지불의사가 있는가?",
 "경쟁사 대비 차별성이 있는가?",
 "창업자/팀의 신뢰성은 높은가?",
 "초기 고객 반응은 어떠한가?",
 "수익모델이 명확한가?",
 "성공 시 큰 기회가 되는가?",
 "기술/운영/법률 리스크는?",
 "창업자의 10년 각오는 확실한가?"
]

PROMPT_TREND_EXTRACT = """
당신은 시장 조사 애널리스트입니다. 제공된 컨텍스트(RAG)만 사용해 최근 5년 {domain} 시장규모(t0→t5)와 5년 CAGR을 산출하세요.
반환 JSON 스키마: {{"cagr_5y": float, "size_t0": float, "size_t5": float, "notes": str}}
모호하면 notes에 가정/출처를 명기하세요.
"""

PROMPT_COMPANY_GROWTH = """
당신은 투자 애널리스트입니다. RAG 컨텍스트에서 {company}의 최근 3년 매출/거래액/유저 등 성장지표를 추출하고 yoy_growth, revenue_growth_yr 딕셔너리를 채우세요.
시장 파이({market_metrics})와 결합해 est_market_share(%)를 추정하고 rationale을 notes에 남기세요.
JSON 스키마: {{"yoy_growth": float|null, "users_growth": float|null, "revenue_growth_yr": dict, "est_market_share": float|null, "notes": str}}
"""

PROMPT_MARKET_SCORE = """
역할: VC 심사역. Bessemer Checklist를 YES/NO/PARTIAL로 채우고, Scorecard(가중치: founder 30, market 25, product 15, moat 10, traction 10, deal 10)를 0~100로 산출.
근거는 수치와 출처 요약을 포함. 최종 verdict는 "투자 유망/보류/회피".
JSON 스키마: {{"bessemer": dict, "score_breakdown": dict, "total_score": float, "verdict": str, "rationale": str}}
"""

# agent/prompt.py
import os
from typing import Any, Dict, List, Optional, Tuple
import json

def hf_generate(prompt: str) -> str:
    """
    텍스트 생성: OpenAI만 사용. 실패 시 폴백 요약문 반환.
    환경변수: OPENAI_API_KEY, (선택) OPENAI_MODEL
    """
    try:
        from openai import OpenAI  # type: ignore
        client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
        model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=400,
        )
        text = (resp.choices[0].message.content or "").strip()
        if text:
            return text
        else:
            print("[hf_generate] OpenAI returned empty text; using fallback")
    except Exception as e:
        print(f"[hf_generate] OpenAI error: {e}; using fallback")

    # 폴백: 간단 요약만 반환 (숫자 미포함)
    return (
        "자료가 제한적이므로 공개 정보와 일반적 산업 추세를 기반으로 보수적으로 요약합니다. "
        "최근 5년간 해당 도메인은 디지털 전환·AI 자동화 확산에 따라 완만한 성장세를 보였고, "
        "데이터·네트워크 효과를 보유한 사업자의 수익성 개선 신호가 관찰됩니다. "
        "대상 기업은 고객 세그먼트 특화/운영 자동화/데이터 활용 역량에서 차별화 여지가 있으나, "
        "실적과 파트너십의 가시성이 중요 리스크로 남습니다."
    )

def tavily_search(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
    """
    Tavily 검색. API 키 없거나 오류면 빈 리스트 반환(크래시 방지).
    """
    api_key = os.environ.get("TAVILY_API_KEY")
    if not api_key:
        return []
    import requests
    url = "https://api.tavily.com/search"
    payload = {
        "api_key": api_key,
        "query": query,
        "search_depth": "advanced",
        "include_answer": True,
        "max_results": max_results,
    }
    try:
        resp = requests.post(url, json=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json()
    except Exception:
        return []

    items: List[Dict[str, Any]] = []
    for r in data.get("results", []):
        items.append({
            "url": r.get("url"),
            "content": (r.get("content") or r.get("title") or "").strip(),
        })
    if not items and data.get("answer"):
        items = [{"url": None, "content": str(data["answer"]).strip()}]
    return items


def extract_market_series_with_llm(context: str, domain: str, company: str) -> Tuple[List[int], List[float], Optional[str], Optional[float]]:
    """
    스니펫 텍스트에서 연도별 시장규모와 단위, 회사 점유율(%)을 LLM으로 구조화 추출.
    반환: (years, sizes, unit, share_pct)
    """
    sys_prompt = (
        "아래 컨텍스트에서 최근 5년의 연도별 시장규모를 추출하라.\n"
        "JSON만 출력하라. 예: {\"unit\":\"조원\", \"series\":[{\"year\":2020,\"size\":1.2},...], \"share_pct\":12.3}"
    )
    prompt = (
        f"도메인: {domain}\n대상: {company}\n컨텍스트:\n{context}\n\n"
        f"{sys_prompt}"
    )
    try:
        raw = hf_generate(prompt)
        txt = raw.strip()

        start = txt.find('{')
        end = txt.rfind('}')
        if start == -1 or end == -1 or end <= start:
            return [], [], None, None
        obj = json.loads(txt[start:end+1])
        unit = obj.get("unit")
        series = obj.get("series", [])
        years = []
        sizes = []
        for it in series:
            y = it.get("year")
            v = it.get("size")
            if isinstance(y, int) and isinstance(v, (int, float)):
                years.append(y)
                sizes.append(float(v))
        share = obj.get("share_pct")
        share_pct = float(share) if isinstance(share, (int, float)) else None
        # 최근 5개만 정렬
        pairs = sorted(zip(years, sizes), key=lambda x: x[0])[-5:]
        if not pairs:
            return [], [], unit, share_pct
        years = [p[0] for p in pairs]
        sizes = [p[1] for p in pairs]
        return years, sizes, unit, share_pct
    except Exception:
        return [], [], None, None
