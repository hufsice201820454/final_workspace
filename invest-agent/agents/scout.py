import json
from typing import Dict

from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

from rag.prompts import system_prompt, SCOUT_SYS_DEFAULT, config_text


def scout_chain(retriever, model: str = "gpt-4o-mini"):
    sys_msg = system_prompt("startup_search", SCOUT_SYS_DEFAULT)
    cfg = config_text("startup_search")
    msgs = [("system", sys_msg)] + ([("system", f"Config:\n{cfg}")] if cfg else []) + [
        (
            "human",
            "Domain={domain}\nQuery={query}\nContext:\n{ctx}\nReturn top 5 as JSON list.",
        )
    ]
    prompt = ChatPromptTemplate.from_messages(msgs)
    llm = ChatOpenAI(model=model, temperature=0)

    def run(domain: str, query: str) -> Dict:
        docs = retriever.get_relevant_documents(query)
        ctx = "\n\n".join(d.page_content[:1000] for d in docs)
        out = (prompt | llm).invoke({"domain": domain, "query": query, "ctx": ctx}).content
        data = []
        try:
            data = json.loads(out)
        except Exception:
            start, end = out.find("["), out.rfind("]")
            if start != -1 and end != -1:
                try:
                    data = json.loads(out[start : end + 1])
                except Exception:
                    data = []
        # pick first startup name and tech text
        target = None
        tech_text = None
        if isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    name = item.get("name") or item.get("company")
                    if name:
                        target = str(name).strip()
                        tech_text = (item.get("tech") or item.get("summary") or item.get("desc") or "").strip() or None
                        break
                else:
                    target = str(item).strip()
                    break
        sources = [d.metadata.get("source") or d.metadata.get("file_path") for d in docs[:5]]
        return {"target": target, "tech_raw": tech_text, "sources": [s for s in sources if s]}

    return run
