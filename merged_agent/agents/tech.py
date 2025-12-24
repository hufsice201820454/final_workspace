from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

from rag.prompts import system_prompt, TECH_SYS_DEFAULT, config_text


def tech_chain(retriever, model: str = "gpt-4o-mini"):
    sys_msg = system_prompt("tech_summary", TECH_SYS_DEFAULT)
    cfg = config_text("tech_summary")
    msgs = [("system", sys_msg)] + ([("system", f"Config:\n{cfg}")] if cfg else []) + [
        (
            "human",
            (
                "대상={name}\n질의={query}\n컨텍스트:\n{ctx}\n"
                "회사 '{name}'에 대한 내용만 요약하고, 일반 개념 설명은 금지. "
                "핵심 기술과 작동원리, 강점/제약을 한국어로 간결 요약."
            ),
        ),
    ]
    prompt = ChatPromptTemplate.from_messages(msgs)
    llm = ChatOpenAI(model=model, temperature=0)

    def run(name: str, query: str) -> str:
        docs = retriever.get_relevant_documents(f"{name} {query} technology product")
        ctx = "\n\n".join(d.page_content[:1200] for d in docs)
        return (prompt | llm).invoke({"name": name, "query": query, "ctx": ctx}).content

    return run
