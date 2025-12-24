from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

from rag.prompts import system_prompt, DECISION_SYS_DEFAULT


def decision_chain(model: str = "gpt-4o-mini"):
    sys_msg = system_prompt("decision", DECISION_SYS_DEFAULT)
    msgs = [("system", sys_msg)] + [
        (
            "human",
            (
                "[입력]\n기술:\n{tech}\n\n시장:\n{market}\n\n경쟁:\n{comp}\n\n"
                "[출력]\nJSON으로: {{verdict: recommend|hold|pass, score: int, rationale: str, missing: string[]}}"
            ),
        ),
    ]
    prompt = ChatPromptTemplate.from_messages(msgs)
    llm = ChatOpenAI(model=model, temperature=0)

    def run(tech: str, market: str, comp: str) -> dict:
        import json

        txt = (prompt | llm).invoke({"tech": tech, "market": market, "comp": comp}).content
        try:
            s = txt.find("{")
            e = txt.rfind("}")
            if s != -1 and e != -1 and e > s:
                return json.loads(txt[s : e + 1])
        except Exception:
            pass
        return {"verdict": "hold", "score": 55, "rationale": "", "missing": []}

    return run
