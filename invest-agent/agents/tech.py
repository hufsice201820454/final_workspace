from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

from rag.prompts import system_prompt, TECH_SYS_DEFAULT, config_text


def tech_chain(retriever, model: str = "gpt-4o-mini"):
    sys_msg = system_prompt("tech_summary", TECH_SYS_DEFAULT)
    cfg = config_text("tech_summary")
    msgs = [("system", sys_msg)] + ([("system", f"Config:\n{cfg}")] if cfg else []) + [
        ("human", "Startup={name}\nContext:\n{ctx}\nSummarize in bullets."),
    ]
    prompt = ChatPromptTemplate.from_messages(msgs)
    llm = ChatOpenAI(model=model, temperature=0)

    def run(name: str, query: str) -> str:
        docs = retriever.get_relevant_documents(f"{name} {query}")
        ctx = "\n\n".join(d.page_content[:1000] for d in docs)
        return (prompt | llm).invoke({"name": name, "ctx": ctx}).content

    return run
