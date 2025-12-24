# agent/market_agent.py
from typing import Dict, Any, List, Tuple, Optional
import re
import os
from langgraph.graph import StateGraph, START, END
from state import EvalState, SourceDoc
from .prompt import hf_generate, tavily_search, extract_market_series_with_llm
from typing import Tuple, Optional
import os

def _score_from_text(text: str) -> float | None:
    # 마지막 줄에 숫자만 단독으로 있는 경우만 점수로 인정
    if not text:
        return None
    for line in reversed((text or "").splitlines()):
        m = re.match(r"\s*([0-9]{1,3}(?:\.[0-9]+)?)\s*$", line)
        if not m:
            continue
        try:
            val = float(m.group(1))
        except Exception:
            continue
        if 0 <= val <= 100:
            return val
    return None

def dedup_and_pick_top(snips: List[Dict[str, Any]], k: int = 4) -> List[Dict[str, Any]]:
    seen = set()
    out = []
    for s in snips:
        key = (s.get("url") or s.get("content")[:50]).lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
        if len(out) >= k:
            break
    return out


def _ensure_result_dir() -> str:
    base = os.path.join(os.path.dirname(__file__), "result")
    os.makedirs(base, exist_ok=True)
    return base


def _normalize_number(num_str: str) -> Optional[float]:
    try:
        s = num_str.replace(",", "").strip()
        return float(s)
    except Exception:
        return None


def _parse_market_series(text: str) -> Tuple[List[int], List[float], str]:
    year_pat = re.compile(r"(20[0-3][0-9])")
    num_unit_pat = re.compile(r"([\d,.]+)\s*(조원|억원|조|억|billion|million)?", re.IGNORECASE)
    pairs: List[Tuple[int, float]] = []
    unit_found: str = ""
    for ln in (text or "").splitlines():
        y_m = year_pat.search(ln)
        if not y_m:
            continue
        y = int(y_m.group(1))
        n_m = num_unit_pat.search(ln)
        if not n_m:
            continue
        num = _normalize_number(n_m.group(1))
        if num is None:
            continue
        unit = n_m.group(2) or unit_found or ""
        if unit and not unit_found:
            unit_found = unit
        pairs.append((y, num))
    pairs = sorted(pairs, key=lambda x: x[0])[-5:]
    years = [p[0] for p in pairs]
    sizes = [p[1] for p in pairs]
    return years, sizes, (unit_found or "")


def _parse_company_share(text: str) -> Optional[float]:
    m = re.search(r"(\d{1,2}(?:\.\d+)?)\s*%", text or "")
    if m:
        try:
            return float(m.group(1))
        except Exception:
            return None
    m = re.search(r"share\s*[:=]\s*0\.(\d+)", text or "", re.IGNORECASE)
    if m:
        try:
            frac = float("0." + m.group(1))
            return round(frac * 100, 2)
        except Exception:
            return None
    return None


def _save_market_charts(company: str, domain: str, years: List[int], sizes: List[float], unit: str, share_pct: Optional[float], source_urls: List[str]) -> List[str]:
    try:
        import matplotlib.pyplot as plt  # type: ignore
    except Exception:
        print("[그래프 저장] matplotlib 미설치로 생성 스킵됨. pip install matplotlib 필요")
        return []

    out_dir = _ensure_result_dir()
    files: List[str] = []

    try:
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.bar([str(y) for y in years], sizes, color="#4C78A8")
        ax.set_title(f"{domain} 시장규모 (최근 {len(years)}년)")
        ax.set_ylabel(unit or "규모")
        ax.set_xlabel("연도")
        src = ", ".join(source_urls[:3])
        if src:
            fig.text(0.01, 0.01, f"출처: {src}", fontsize=8)
        fname = f"market_size_{domain}_{company}.png".replace(" ", "_")
        path = os.path.join(out_dir, fname)
        fig.tight_layout()
        fig.savefig(path, dpi=150)
        plt.close(fig)
        files.append(path)
    except Exception:
        pass

    if share_pct is not None:
        try:
            fig, ax = plt.subplots(figsize=(4, 4))
            sp = max(0.0, min(100.0, share_pct))
            vals = [sp, 100.0 - sp]
            labels = [company, "Others"]
            ax.pie(vals, labels=labels, startangle=90, autopct="%1.1f%%")
            ax.set_title(f"{company} 시장점유율")
            src = ", ".join(source_urls[:3])
            if src:
                fig.text(0.01, 0.01, f"출처: {src}", fontsize=8)
            fname = f"market_share_{domain}_{company}.png".replace(" ", "_")
            path = os.path.join(out_dir, fname)
            fig.tight_layout()
            fig.savefig(path, dpi=150)
            plt.close(fig)
            files.append(path)
        except Exception:
            pass

    return files


def _ensure_result_dir() -> str:
    base = os.path.join(os.path.dirname(__file__), "result")
    os.makedirs(base, exist_ok=True)
    return base


def _normalize_number(num_str: str) -> Optional[float]:
    try:
        s = num_str.replace(",", "").strip()
        return float(s)
    except Exception:
        return None


def _parse_market_series(text: str) -> Tuple[List[int], List[float], str]:
    """텍스트에서 연도-규모 페어를 단순 정규식으로 추출 (최근 5개)."""
    year_pat = re.compile(r"(20[0-3][0-9])")
    num_unit_pat = re.compile(r"([\d,.]+)\s*(조원|억원|조|억|billion|million)?", re.IGNORECASE)
    pairs: List[Tuple[int, float]] = []
    unit_found: str = ""
    for ln in (text or "").splitlines():
        y_m = year_pat.search(ln)
        if not y_m:
            continue
        y = int(y_m.group(1))
        n_m = num_unit_pat.search(ln)
        if not n_m:
            continue
        num = _normalize_number(n_m.group(1))
        if num is None:
            continue
        unit = n_m.group(2) or unit_found or ""
        if unit and not unit_found:
            unit_found = unit
        pairs.append((y, num))
    pairs = sorted(pairs, key=lambda x: x[0])[-5:]
    years = [p[0] for p in pairs]
    sizes = [p[1] for p in pairs]
    return years, sizes, (unit_found or "")


def _parse_company_share(text: str) -> Optional[float]:
    m = re.search(r"(\d{1,2}(?:\.\d+)?)\s*%", text or "")
    if m:
        try:
            return float(m.group(1))
        except Exception:
            return None
    m = re.search(r"share\s*[:=]\s*0\.(\d+)", text or "", re.IGNORECASE)
    if m:
        try:
            frac = float("0." + m.group(1))
            return round(frac * 100, 2)
        except Exception:
            return None
    return None


def _save_market_charts(company: str, domain: str, years: List[int], sizes: List[float], unit: str, share_pct: Optional[float], source_urls: List[str]) -> List[str]:
    try:
        import matplotlib.pyplot as plt  # type: ignore
    except Exception:
        # matplotlib 미설치 시 건너뜀
        return []

    out_dir = _ensure_result_dir()
    files: List[str] = []

    # 시장규모 막대그래프
    try:
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.bar([str(y) for y in years], sizes, color="#4C78A8")
        ax.set_title(f"{domain} 시장규모 (최근 {len(years)}년)")
        ax.set_ylabel(unit or "규모")
        ax.set_xlabel("연도")
        src = ", ".join(source_urls[:3])
        if src:
            fig.text(0.01, 0.01, f"출처: {src}", fontsize=8)
        fname = f"market_size_{domain}_{company}.png".replace(" ", "_")
        path = os.path.join(out_dir, fname)
        fig.tight_layout()
        fig.savefig(path, dpi=150)
        plt.close(fig)
        files.append(path)
    except Exception:
        pass

    # 점유율 파이차트(가능 시)
    if share_pct is not None:
        try:
            fig, ax = plt.subplots(figsize=(4, 4))
            vals = [max(0.0, min(100.0, share_pct)), max(0.0, 100.0 - max(0.0, min(100.0, share_pct)))]
            labels = [company, "Others"]
            ax.pie(vals, labels=labels, startangle=90, autopct="%1.1f%%")
            ax.set_title(f"{company} 시장점유율")
            src = ", ".join(source_urls[:3])
            if src:
                fig.text(0.01, 0.01, f"출처: {src}", fontsize=8)
            fname = f"market_share_{domain}_{company}.png".replace(" ", "_")
            path = os.path.join(out_dir, fname)
            fig.tight_layout()
            fig.savefig(path, dpi=150)
            plt.close(fig)
            files.append(path)
        except Exception:
            pass

    return files

def build_market_agent_graph():
    """
    START -> market -> END
    - Tavily로 산업/회사 스니펫 수집(없어도 OK)
    - 요약 + 마지막 줄 0~100 강제
    - 숫자 실패 시 보수적 55로 보정
    """
    def market_node(state: Dict[str, Any]) -> Dict[str, Any]:
        company = state["target_company"]
        domain = state["domain"]

        q1 = f"{domain} 시장 규모 5년 CAGR 리포트 한국 글로벌 pdf"
        q2 = f"{company} 매출 성장률 거래액 유저수 IR 기사"
        s1 = tavily_search(q1, max_results=8)
        s2 = tavily_search(q2, max_results=8)
        picks = dedup_and_pick_top(s1 + s2, k=8)
        # 숫자 포함 가능성 높이기 위한 추가 검색
        s_extra1 = tavily_search(q1 + " 연도별 시장 규모 2019 2020 2021 2022 2023 2024", max_results=6)
        s_extra2 = tavily_search(q2 + " 매출 점유율 시장규모 % 연도별", max_results=6)
        picks = dedup_and_pick_top(picks + s_extra1 + s_extra2, k=8)

        lines = []
        for s in picks:
            c = (s.get("content") or "").strip()
            if c:
                lines.append("- " + c[:400])
        context = "\n".join(lines[:20])

        prompt = (
            f"역할: VC 시장 애널리스트\n"
            f"도메인: {domain}\n대상: {company}\n"
            f"아래 자료(있으면 참고)를 기반으로 최근 5년 산업 흐름 3~5문장으로 회사 성장 신호를 3~5문장으로 한국어 요약하라.\n"
            f"마지막 줄에는 0~100 중 하나의 숫자만 출력해라(다른 문자 금지). 숫자는 '시장 매력도 점수'다.\n"
            f"시장 매력도 점수 바로 윗줄에 시장 매력도 점수를 판단하는 기준을 번호를 매겨서 표현하라. CAGR점수는 반드시 포함하며 CAGR이 몇인지 표기한다.\n"
            f"시장 매력도 점수를 판단하는 기준에 전반적인 가중치를 표기하라\n\n"
            f"[자료]\n{context}\n\n[요약]"
        )
        gen = hf_generate(prompt).strip()
        score = _score_from_text(gen)
        if score is None:
            score = 55.0
            gen = (gen + "\n55").strip()

        # 그래프 생성: 정규식 → 실패 시 LLM 구조화 추출
        years, sizes, unit = _parse_market_series(context)
        share = _parse_company_share(context)
        if not years or not sizes:
            ly, ls, lu, lshare = extract_market_series_with_llm(context, domain, company)
            years = years or ly
            sizes = sizes or ls
            unit = unit or (lu or "")
            share = share if share is not None else lshare
        urls = [s.get("url") for s in picks if isinstance(s, dict) and s.get("url")]  # type: ignore
        if years and sizes:
            paths = _save_market_charts(company, domain, years, sizes, unit, share, urls)
            if paths:
                print(f"[그래프 저장] {len(paths)}개 생성 완료:")
                for p in paths:
                    print(" -", p)
            else:
                print("[그래프 저장] 생성 시도했으나 파일이 만들어지지 않음")

        return {
            "market_summary": gen,
            "market_score": score,
            "search_snippets": picks,
        }

    g = StateGraph(dict)
    g.add_node("market", market_node)
    g.add_edge(START, "market")
    g.add_edge("market", END)
    compiled = g.compile()

    class _Compiled:
        def __init__(self, c): self._c = c
        def invoke(self, st: EvalState) -> EvalState:
            d = {"target_company": st.target_company, "domain": st.domain}
            out = self._c.invoke(d)
            st.market_summary = out.get("market_summary", st.market_summary)
            st.market_score = out.get("market_score", st.market_score)
            if out.get("search_snippets"): st.search_snippets = out["search_snippets"]
            return st

    class _Graph:
        def __init__(self): self._compiled = compiled
        def compile(self) -> _Compiled: return _Compiled(self._compiled)

    return _Graph()
