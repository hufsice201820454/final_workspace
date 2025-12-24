from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from typing import List, Tuple

from rag.prompts import system_prompt, MARKET_SYS_DEFAULT, config_text
from utils.charts import parse_year_series, save_market_charts, parse_share_pct


def market_chain(retriever, model: str = "gpt-4o-mini", charts_dir: str | None = None):
    sys_msg = system_prompt("market_eval", MARKET_SYS_DEFAULT)
    cfg = config_text("market_eval")
    msgs = [("system", sys_msg)] + ([("system", f"Config:\n{cfg}")] if cfg else []) + [
        (
            "human",
            (
                "도메인={domain}\n대상={name}\n컨텍스트:\n{ctx}\n"
                "회사 '{name}' 중심으로 서술하고 일반 개념 설명은 금지. "
                "최근 5년 산업 흐름과 회사 성장 신호를 한국어로 3~5문장 요약. 마지막 줄에는 0~100 숫자만 출력."
            ),
        ),
    ]
    prompt = ChatPromptTemplate.from_messages(msgs)
    llm = ChatOpenAI(model=model, temperature=0)

    def _llm_extract_series(ctx: str) -> Tuple[List[int], List[float], str]:
        try:
            jprompt = (
                f"역할: VC 시장 애널리스트\n"
                f"아래 컨텍스트에서 최근 5년의 연도별 시장규모를 추출하라.\n"
                f"아래 자료(있으면 참고)를 기반으로 최근 5년 산업 흐름 3~5문장으로 회사 성장 신호를 3~5문장으로 한국어 요약하라.\n"
                f"마지막 줄에는 0~100 중 하나의 숫자만 출력해라(다른 문자 금지). 숫자는 '시장 매력도 점수'다.\n"
                f"시장 매력도 점수 바로 윗줄에 시장 매력도 점수를 판단하는 기준을 번호를 매겨서 표현하라. CAGR점수는 반드시 포함하며 CAGR이 몇인지 표기한다.\n"
                f"시장 매력도 점수를 판단하는 기준에 전반적인 가중치를 표기하라\n\n"
                "JSON만 출력: {\"unit\":\"조원|억원|billion|million\", \"series\":[{\"year\":2020,\"size\":1.2}, ...]}\n"
                "컨텍스트:\n" + (ctx or "")
            )
            txt = (llm.invoke(jprompt).content or "").strip()
            s = txt.find("{")
            e = txt.rfind("}")
            if s == -1 or e == -1 or e <= s:
                return [], [], ""
            import json

            obj = json.loads(txt[s : e + 1])
            unit = obj.get("unit") or ""
            series = obj.get("series") or []
            pairs = []
            for it in series:
                y = it.get("year")
                v = it.get("size")
                if isinstance(y, int) and isinstance(v, (int, float)):
                    pairs.append((y, float(v)))
            pairs = sorted(pairs, key=lambda x: x[0])[-5:]
            if not pairs:
                return [], [], unit
            years = [p[0] for p in pairs]
            sizes = [p[1] for p in pairs]
            return years, sizes, unit
        except Exception:
            return [], [], ""

    def run(domain: str, name: str) -> str:
        docs = retriever.get_relevant_documents(f"{domain} {name} market size CAGR revenue users")
        ctx = "\n\n".join(d.page_content[:1200] for d in docs)
        out = (prompt | llm).invoke({"domain": domain, "name": name, "ctx": ctx}).content

        # optional charts from context
        if charts_dir:
            years, sizes, unit = parse_year_series(ctx)
            if not (years and sizes):
                # LLM 보강 추출 시도
                ly, ls, lu = _llm_extract_series(ctx)
                years, sizes, unit = years or ly, sizes or ls, unit or lu
            if years and sizes:
                urls: List[str] = []
                try:
                    urls = [m.metadata.get("source") for m in docs if getattr(m, "metadata", None)]  # type: ignore
                except Exception:
                    pass
                # 시장점유율(가능 시) 추출
                share = parse_share_pct(ctx)
                paths = save_market_charts(charts_dir, name, domain, years, sizes, unit, share, urls)
                if paths:
                    print(f"[Charts] saved {len(paths)} file(s):")
                    for p in paths:
                        print(" -", p)
                else:
                    print("[Charts] attempted save, but no files were created")
            else:
                print("[Charts] skipped (no year-size series parsed from context)")
        return out

    return run
