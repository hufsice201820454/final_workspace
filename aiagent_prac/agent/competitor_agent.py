# agent/competitor_agent.py
from typing import Dict, Any, List
from langgraph.graph import StateGraph, START, END
from state import EvalState
from .prompt import hf_generate, tavily_search

def build_competitor_agent_graph():
    def comp_node(state: Dict[str, Any]) -> Dict[str, Any]:
        company = state["target_company"]
        domain = state["domain"]

        q = f"{company} {domain} 경쟁사 비교 차별화 기술 가격모델 고객 파트너십"
        s = tavily_search(q, max_results=8)

        lines = []
        for it in s:
            c = (it.get("content") or "").strip()
            if c:
                lines.append("- " + c[:300])
        context = "\n".join(lines[:12])

        prompt = (
            f"역할: 전략 컨설턴트\n"
            f"대상: {company} / 도메인: {domain}\n"
            f"지시:\n"
            f"1) 아래 자료(있으면 참고)만 사용하여 경쟁 구도를 3~5문장으로 요약하라.\n"
            f"2) 동일/인접 세그먼트에서 {company}와 직접적으로 비교 가능한 상위 3개 경쟁사를 선정하라. 근거 부족 시 '불명' 표기.\n"
            f"3) 아래 비교표를 채워라. 숫자/사실이 자료에 있을 때만 기입하고, 없으면 '불명'으로 표기.\n"
            f"4) 마지막에 '차별화 포인트'(3개)와 '리스크/보완과제'(3개) bullet을 제시하고, 최종 판정을 '우위/비슷/열위' 중 하나로 적시하라.\n\n"
            f"[자료]\n{context}\n\n"
            f"[출력 형식(그대로 따를 것)]\n"
            f"경쟁 구도 요약:\n"
            f"- \n- \n- \n\n"
            f"비교표 (표만, 머리말 포함):\n"
            f"| 기준 | {company} | 경쟁사A | 경쟁사B | 경쟁사C |\n"
            f"|---|---|---|---|---|\n"
            f"| 핵심 고객/세그먼트 |  |  |  |  |\n"
            f"| 제공 범위(제품/서비스) |  |  |  |  |\n"
            f"| 가격/수익모델 |  |  |  |  |\n"
            f"| 기술/자동화(예: WMS/TMS/로봇) |  |  |  |  |\n"
            f"| 통합/생태계(파트너·API) |  |  |  |  |\n"
            f"| SLA/품질(지표·보장) |  |  |  |  |\n"
            f"| 규모지표(매출·유저·거래액) |  |  |  |  |\n"
            f"| 강점 |  |  |  |  |\n"
            f"| 약점 |  |  |  |  |\n\n"
            f"차별화 포인트(3개):\n"
            f"- \n- \n- \n\n"
            f"리스크/보완과제(3개):\n"
            f"- \n- \n- \n\n"
            f"최종 판정: 우위/비슷/열위 중 1개\n\n"
            f"작성 규칙:\n"
            f"- 자료에 없는 값은 '불명'으로 표기(추측 금지).\n"
            f"- 문장은 간결하게. 수치/사실은 있으면 우선 사용.\n"
            f"- 표/섹션 외 불필요한 텍스트 출력 금지.\n"
        )
        gen = hf_generate(prompt).strip()
        if not gen:
            gen = (
                "경쟁 환경 요약 불가. 최소 입력으로 가정 기반 차별화 3개 제시:\n"
                "- 고객 세그먼트 특화\n- 운영 자동화 구현도\n- 데이터/파트너십 우위"
            )

        return {"competitor_diff": gen, "search_snippets": s}

    g = StateGraph(dict)
    g.add_node("comp", comp_node)
    g.add_edge(START, "comp")
    g.add_edge("comp", END)
    compiled = g.compile()

    class _Compiled:
        def __init__(self, c): self._c = c
        def invoke(self, st: EvalState) -> EvalState:
            d = {"target_company": st.target_company, "domain": st.domain}
            out = self._c.invoke(d)
            st.competitor_diff = out.get("competitor_diff", st.competitor_diff)
            if out.get("search_snippets"): st.search_snippets = out["search_snippets"]
            return st

    class _Graph:
        def __init__(self): self._compiled = compiled
        def compile(self) -> _Compiled: return _Compiled(self._compiled)

    return _Graph()
