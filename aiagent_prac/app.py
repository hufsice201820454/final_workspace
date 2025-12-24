# app.py
import os
from dotenv import load_dotenv  # type: ignore

# .env 로드 (aiagent_prac/.env)
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), ".env"))

from state import EvalState
from agent.market_agent import build_market_agent_graph
from agent.competitor_agent import build_competitor_agent_graph

# ▶ 회사/도메인 지정 (환경변수로도 가능)
TARGET_COMPANY = os.environ.get("TARGET_COMPANY", "두핸즈")  # 예: thevc.kr에서 확인 가능한 이름
TARGET_DOMAIN  = os.environ.get("TARGET_DOMAIN",  "물류")    # "유통" 또는 "물류"

market_graph = build_market_agent_graph()
comp_graph   = build_competitor_agent_graph()

def run_market_then_comp(target_company: str, domain: str) -> EvalState:
    s = EvalState(target_company=target_company, domain=domain)
    s = market_graph.compile().invoke(s)
    s = comp_graph.compile().invoke(s)
    return s

if __name__ == "__main__":
    out = run_market_then_comp(TARGET_COMPANY, TARGET_DOMAIN)

    print("[시장 요약]\n")
    print(out.market_summary or "(요약 없음)")

    print("\n[시장 매력도 점수]", out.market_score)

    print("\n[경쟁사 대비 차별화]\n")
    print(out.competitor_diff or "(비교 없음)")
