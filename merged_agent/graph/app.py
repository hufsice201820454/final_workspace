from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import List, Literal, Optional, TypedDict

from langgraph.graph import END, StateGraph

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

# Load env
try:
    from dotenv import load_dotenv  # type: ignore

    load_dotenv()  # CWD
    load_dotenv(BASE / ".env")  # merged_agent/.env
    load_dotenv(BASE.parent / ".env")  # workspace/.env
except Exception:
    pass

from rag.loaders import load_dir
from rag.vector import as_retriever, build_index
from agents.scout import scout_chain
from agents.tech import tech_chain
from agents.market import market_chain
from agents.competitor import competitor_chain
from agents.decision import decision_chain
from agents.report import (
    write_report,
    generate_project_readme_md,
    write_text,
    write_docx_report,
)
from db.postgres import (
    get_engine,
    log_run,
    upsert_startup,
    update_startup_columns,
    get_startup_by_name,
    add_startup_sources,
)


class S(TypedDict, total=False):
    domain: str
    query: str
    target: Optional[str]
    tech_raw: Optional[str]
    tech: Optional[str]
    market: Optional[str]
    comp: Optional[str]
    decision: Optional[Literal["recommend", "hold", "pass"]]
    score: Optional[int]
    rationale: Optional[str]
    sources: List[str]
    report_path: Optional[str]
    report_docx_path: Optional[str]
    candidates: Optional[List[dict]]
    cand_idx: Optional[int]


INDEX_DIR = BASE / ".index"
DATA_DIRS = {
    "scout": BASE / "data" / "scout",
    "tech": BASE / "data" / "tech",
    "market": BASE / "data" / "market",
    "comp": BASE / "data" / "competitors",
}


def prepare():
    INDEX_DIR.mkdir(exist_ok=True)
    retrievers = {}
    for name, d in DATA_DIRS.items():
        idx_dir = INDEX_DIR / name
        if not idx_dir.exists():
            docs = load_dir(str(d))
            build_index(docs, str(idx_dir))
        if idx_dir.exists() and any(idx_dir.iterdir()):
            retrievers[name] = as_retriever(str(idx_dir))
    return retrievers


IDX = prepare()
PG_ENGINE = get_engine()
if PG_ENGINE:
    print("[DB] connected (POSTGRES_DSN detected)")
else:
    print("[DB] disabled (no or invalid POSTGRES_DSN)")


class _NullRetriever:
    def get_relevant_documents(self, *_args, **_kwargs):
        return []


def n_scout(s: S):
    run = scout_chain(IDX.get("scout", _NullRetriever()))
    # If target is pre-seeded (TARGET env or injected candidates), respect it and skip LLM override
    if s.get("target"):
        s.setdefault("sources", []).append("scout")
        if PG_ENGINE and s.get("target"):
            upsert_startup(
                PG_ENGINE,
                domain=s.get("domain", ""),
                query=s.get("query", ""),
                name=s["target"],  # type: ignore[index]
                tech_raw=s.get("tech_raw"),
            )
        return s
    cands = s.get("candidates") or []
    idx = s.get("cand_idx") if s.get("cand_idx") is not None else 0
    used_existing = False
    if cands and idx < len(cands):
        cand = cands[idx]
        s["cand_idx"] = idx + 1
        s["target"] = cand.get("name") or s.get("target")
        s["tech_raw"] = cand.get("tech") or s.get("tech_raw")
        used_existing = True
    else:
        res = run(s["domain"], s["query"])  # type: ignore[index]
        first = {}
        if res.get("target"):
            first = {"name": res.get("target"), "tech": res.get("tech_raw")}
        s["candidates"] = [first] if first else []
        s["cand_idx"] = 1 if first else 0
        s["target"] = first.get("name") if first else s.get("target") or "TOP-1-STARTUP"
        s["tech_raw"] = first.get("tech") if first else s.get("tech_raw")
        s["sources"] = s.get("sources", []) + (res.get("sources") or ["scout"])  # type: ignore[arg-type]

    if PG_ENGINE and s.get("target"):
        upsert_startup(
            PG_ENGINE,
            domain=s.get("domain", ""),
            query=s.get("query", ""),
            name=s["target"],  # type: ignore[index]
            tech_raw=s.get("tech_raw"),
        )
        print(f"[DB] upsert startup: name='{s['target']}' domain='{s.get('domain','')}'")
        if not used_existing and s.get("sources"):
            try:
                add_startup_sources(PG_ENGINE, s["target"], list(dict.fromkeys(s["sources"]))[:10])  # type: ignore[arg-type]
            except Exception:
                pass
    return s


def n_tech(s: S):
    run = tech_chain(IDX.get("tech", _NullRetriever()))
    if PG_ENGINE and s.get("target"):
        rec = get_startup_by_name(PG_ENGINE, s["target"])  # type: ignore[arg-type]
        if rec and rec.get("tech_raw"):
            s["tech_raw"] = rec.get("tech_raw")
    s["tech"] = run(s["target"], s["query"])  # always callable
    if PG_ENGINE and s.get("target"):
        update_startup_columns(PG_ENGINE, s["target"], {"tech_summary": s.get("tech")})  # type: ignore[arg-type]
        print(f"[DB] update tech_summary for '{s['target']}'")
    s.setdefault("sources", []).append("tech")
    return s


def n_market(s: S):
    charts_dir = str(BASE / "outputs" / "charts")
    run = market_chain(IDX.get("market", _NullRetriever()), charts_dir=charts_dir)
    s["market"] = run(s["domain"], s["target"])  # always callable
    if PG_ENGINE and s.get("target"):
        update_startup_columns(PG_ENGINE, s["target"], {"market_eval": s.get("market")})  # type: ignore[arg-type]
        print(f"[DB] update market_eval for '{s['target']}'")
    s.setdefault("sources", []).append("market")
    return s


def n_comp(s: S):
    run = competitor_chain(IDX.get("comp", _NullRetriever()))
    s["comp"] = run(s["domain"], s["target"])  # always callable
    if PG_ENGINE and s.get("target"):
        update_startup_columns(PG_ENGINE, s["target"], {"competitor_analysis": s.get("comp")})  # type: ignore[arg-type]
        print(f"[DB] update competitor_analysis for '{s['target']}'")
    s.setdefault("sources", []).append("competitors")
    return s


def n_decision(s: S):
    run = decision_chain()
    if PG_ENGINE and s.get("target"):
        rec = get_startup_by_name(PG_ENGINE, s["target"])  # type: ignore[arg-type]
        if rec:
            s["tech"] = rec.get("tech_summary") or s.get("tech")
            s["market"] = rec.get("market_eval") or s.get("market")
            s["comp"] = rec.get("competitor_analysis") or s.get("comp")
    out = run(s.get("tech") or "", s.get("market") or "", s.get("comp") or "")
    s["decision"] = out.get("verdict")  # type: ignore[assignment]
    s["score"] = out.get("score")  # type: ignore[assignment]
    s["rationale"] = out.get("rationale")  # type: ignore[assignment]
    if PG_ENGINE and s.get("target"):
        update_startup_columns(
            PG_ENGINE,
            s["target"],  # type: ignore[arg-type]
            {"decision": s.get("decision"), "score": s.get("score"), "rationale": s.get("rationale")},
        )
        print(f"[DB] update decision/score for '{s['target']}' -> {s.get('decision')} / {s.get('score')}")
    if s["decision"] == "hold" and out.get("missing"):
        s["query"] = s["query"] + " " + " ".join(out["missing"])  # type: ignore[index]
    return s


def n_report(s: S):
    s["report_path"] = write_report(
        verdict=s.get("decision") or "hold",
        score=s.get("score") or 0,
        rationale=s.get("rationale") or "",
        tech=s.get("tech") or "",
        market=s.get("market") or "",
        comp=s.get("comp") or "",
        actions="추가 레퍼런스/실사용 고객 MRR 증빙 요청",
        sources=s.get("sources") or [],
        path=str(BASE / "outputs" / "investment_report.md"),
    )
    docx_path = write_docx_report(
        verdict=s.get("decision") or "hold",
        score=s.get("score") or 0,
        rationale=s.get("rationale") or "",
        tech=s.get("tech") or "",
        market=s.get("market") or "",
        comp=s.get("comp") or "",
        actions="추가 레퍼런스/실사용 고객 MRR 증빙 요청",
        sources=s.get("sources") or [],
        path=str(BASE / "outputs" / "investment_report.docx"),
    )
    if docx_path:
        s["report_docx_path"] = docx_path
    readme_md = generate_project_readme_md(s)
    write_text(str(BASE / "outputs" / "README.md"), readme_md)
    log_run(PG_ENGINE, s)
    return s


def main():
    domain = os.environ.get("DOMAIN", "물류")
    query = os.environ.get("QUERY", "SMB 풀필먼트 자동화")
    # Fixed target company: env TARGET (or TARGET_COMPANY) with default "두핸즈"
    target = os.environ.get("TARGET") or os.environ.get("TARGET_COMPANY") or "두핸즈"
    target_env = os.environ.get("TARGET")

    # Optional: preload candidates from env/file (e.g., Tavily results from agent_)
    cand_list: List[dict] = []
    try:
        import json, re
        cand_json = os.environ.get("CANDIDATES_JSON")
        cand_file = os.environ.get("CANDIDATE_FILE")

        def _parse_any(txt: str):
            try:
                obj = json.loads(txt)
            except Exception:
                return []
            # Accept either a list or an object with ai_startups/companies keys
            if isinstance(obj, list):
                return obj
            if isinstance(obj, dict):
                for k in ["ai_startups", "startups", "companies", "items", "results"]:
                    if isinstance(obj.get(k), list):
                        return obj.get(k)  # type: ignore
            return []

        raw: List[dict] = []
        if cand_json:
            raw = _parse_any(cand_json)
        elif cand_file:
            try:
                txt = Path(cand_file).read_text(encoding="utf-8")
                raw = _parse_any(txt)
            except Exception:
                raw = []

        # Normalize and filter: require a non-generic name; dedupe by lowercase name
        deny = {"it", "ai", "logistics", "warehouse", "company", "startup"}
        seen = set()
        for it in raw or []:
            if not isinstance(it, dict):
                continue
            name = str(it.get("name") or "").strip()
            if not name:
                continue
            key = name.lower()
            if key in seen:
                continue
            if key in deny or len(name) < 2:
                continue
            tech = (it.get("tech") or it.get("summary") or "")
            # Optional: prefer candidates whose segment mentions domain keyword
            seg = str(it.get("segment") or "").lower()
            dom_kw = domain.lower()
            if dom_kw and seg and dom_kw not in seg:
                # keep, but de-prioritize by appending at tail later if needed
                pass
            seen.add(key)
            cand_list.append({"name": name, "tech": tech})
    except Exception:
        cand_list = []

    sg = StateGraph(S)
    sg.add_node("scout", n_scout)
    sg.add_node("tech", n_tech)
    sg.add_node("market", n_market)
    sg.add_node("comp", n_comp)
    sg.add_node("decision", n_decision)
    sg.add_node("report", n_report)

    sg.add_edge("scout", "tech")
    sg.add_edge("tech", "market")
    sg.add_edge("market", "comp")
    sg.add_edge("comp", "decision")
    sg.add_edge("decision", "report")
    sg.set_entry_point("scout")

    app = sg.compile()
    state: S = {"domain": domain, "query": query, "target": target}
    # If a fixed TARGET is provided, set it up-front
    # If candidate list is provided, seed it (n_scout prefers provided candidates)
    if cand_list:
        # Normalize minimal fields for compatibility with n_scout
        norm = []
        for it in cand_list:
            if isinstance(it, dict) and it.get("name"):
                norm.append({"name": it.get("name"), "tech": it.get("tech")})
        if norm:
            state["candidates"] = norm
            state["cand_idx"] = 0
            if not state.get("target"):
                state["target"] = norm[0]["name"]
    out = app.invoke(state)
    print("[Decision]", out.get("decision"), out.get("score"))
    print("[Report]", out.get("report_path"))


if __name__ == "__main__":
    main()
