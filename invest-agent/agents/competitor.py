from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

from rag.prompts import system_prompt, COMP_SYS_DEFAULT, config_text


def competitor_chain(retriever, model: str = "gpt-4o-mini"):
    sys_msg = system_prompt("competitor_analysis", COMP_SYS_DEFAULT)
    cfg = config_text("competitor_analysis")
    msgs = [("system", sys_msg)] + ([("system", f"Config:\n{cfg}")] if cfg else []) + [
        (
            "human",
            (
                "역할: 전략 컨설턴트\n"
                "대상: {name} / 도메인: {domain}\n"
                "지시:\n"
                "1) 아래 자료(있으면 참고)만 사용하여 경쟁 구도를 3~5문장으로 요약하라.\n"
                "2) 동일/인접 세그먼트에서 {name}와 직접적으로 비교 가능한 상위 3개 경쟁사를 선정하라. 근거 부족 시 '불명' 표기.\n"
                "3) 아래 비교표를 채워라. 숫자/사실이 자료에 있을 때만 기입하고, 없으면 '불명'으로 표기.\n"
                "4) 마지막에 '차별화 포인트'(3개)와 '리스크/보완과제'(3개) bullet을 제시하고, 최종 판정을 '우위/비슷/열위' 중 하나로 적시하라.\n\n"
                "[자료]\n{ctx}\n\n"
                "[출력 형식(그대로 따를 것)]\n"
                "경쟁 구도 요약:\n"
                "- \n- \n- \n\n"
                "비교표 (표만, 머리말 포함):\n"
                "| 기준 | {name} | 경쟁사A | 경쟁사B | 경쟁사C |\n"
                "|---|---|---|---|---|\n"
                "| 핵심 고객/세그먼트 |  |  |  |  |\n"
                "| 제공 범위(제품/서비스) |  |  |  |  |\n"
                "| 가격/수익모델 |  |  |  |  |\n"
                "| 기술/자동화(예: WMS/TMS/로봇) |  |  |  |  |\n"
                "| 통합/생태계(파트너·API) |  |  |  |  |\n"
                "| SLA/품질(지표·보장) |  |  |  |  |\n"
                "| 규모지표(매출·유저·거래액) |  |  |  |  |\n"
                "| 강점 |  |  |  |  |\n"
                "| 약점 |  |  |  |  |\n\n"
                "차별화 포인트(3개):\n"
                "- \n- \n- \n\n"
                "리스크/보완과제(3개):\n"
                "- \n- \n- \n\n"
                "최종 판정: 우위/비슷/열위 중 1개\n\n"
                "작성 규칙:\n"
                "- 자료에 없는 값은 '불명'으로 표기(추측 금지).\n"
                "- 문장은 간결하게. 수치/사실은 있으면 우선 사용.\n"
                "- 표/섹션 외 불필요한 텍스트 출력 금지.\n"
            ),
        ),
    ]
    prompt = ChatPromptTemplate.from_messages(msgs)
    llm = ChatOpenAI(model=model, temperature=0)

    def run(domain: str, name: str) -> str:
        docs = retriever.get_relevant_documents(f"{domain} competitors {name}")
        ctx = "\n\n".join(d.page_content[:1200] for d in docs)
        return (prompt | llm).invoke({"domain": domain, "name": name, "ctx": ctx}).content

    return run
