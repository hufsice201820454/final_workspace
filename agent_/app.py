"""Main execution script for the AI logistics startup discovery pipeline."""

import json
import os
import sys
from langgraph.graph import StateGraph

# Add the current directory to sys.path to ensure modules are found
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from common.schemas import State
from common.settings import TAVILY_API_KEY, OPENAI_API_KEY, AI_HINTS
from common.clients import Tavily, OAI
from agents.logistics_search_agent import logistics_startup_search
from agents.ai_filter_agent import ai_filter_agent

def build_graph():
    """Builds the LangGraph pipeline."""
    tav = Tavily(TAVILY_API_KEY)
    oai = OAI()
    graph = StateGraph(State)
    graph.add_node("logistics_search", lambda s: logistics_startup_search(s, tav))
    graph.add_node("ai_filter", lambda s: ai_filter_agent(s, tav, oai))
    graph.set_entry_point("logistics_search")
    graph.add_edge("logistics_search", "ai_filter")
    return graph.compile()

def main() -> None:
    """Main function to run the pipeline and print the results."""
    if not TAVILY_API_KEY:
        raise SystemExit("TAVILY_API_KEY is not set")
    if not OPENAI_API_KEY:
        raise SystemExit("OPENAI_API_KEY is not set")

    app = build_graph()
    init_state: State = {
        "params_search": {
            "geo": "KR+Global",
            "k": 50,
            "must_exclude": ["course", "training", "webinar", "event", "conference", "job", "hiring"],
        },
        "params_filter": {
            "ai_keywords": AI_HINTS,
            "require_evidence": False,
            "max_ai_candidates": 5,
        },
    }

    output = app.invoke(init_state)
    ai_startups = output.get("ai_candidates", [])
    print(
        json.dumps(
            {
                "ai_startups": [
                    {
                        "name": item.get("name"),
                        "country": item.get("country"),
                        "segment": item.get("segment"),
                        "summary": item.get("summary"),
                        "source_url": item.get("url"),
                    }
                    for item in ai_startups
                ]
            },
            ensure_ascii=False,
            indent=2,
        )
    )

if __name__ == "__main__":
    main()
