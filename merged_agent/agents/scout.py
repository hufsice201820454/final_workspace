from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

from rag.prompts import system_prompt, SCOUT_SYS_DEFAULT, config_text


def scout_chain(retriever, model: str = "gpt-4o-mini"):
    sys_msg = system_prompt("startup_search", SCOUT_SYS_DEFAULT)
    cfg = config_text("startup_search")
    msgs = [("system", sys_msg)] + ([("system", f"Config:\n{cfg}")] if cfg else []) + [
        (
            "human",
            (
                "도메인={domain}\n질의={query}\n컨텍스트:\n{ctx}\n"
                "회사명 1개와 기술 요약(raw)를 JSON으로 반환: {{\"target\": string, \"tech_raw\": string}}"
            ),
        ),
    ]
    prompt = ChatPromptTemplate.from_messages(msgs)
    llm = ChatOpenAI(model=model, temperature=0)

    def run(domain: str, query: str) -> dict:
        docs = retriever.get_relevant_documents(f"{domain} {query}")
        ctx = "\n\n".join(d.page_content[:800] for d in docs)
        txt = (prompt | llm).invoke({"domain": domain, "query": query, "ctx": ctx}).content
        # best-effort JSON extraction
        import json

        try:
            s = txt.find("{")
            e = txt.rfind("}")
            if s != -1 and e != -1 and e > s:
                return json.loads(txt[s : e + 1])
        except Exception:
            pass
        return {"target": None, "tech_raw": None}

    return run
