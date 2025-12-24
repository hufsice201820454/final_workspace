Invest Agent (LangGraph)

Purpose
- Startup scouting → Tech summary → Market eval → Competitor compare → Investment decision (RAG) → Hold loop or Report.
- Stores per-startup data in PostgreSQL: name, tech_raw, tech_summary, market_eval, competitor_analysis, decision, score, rationale.
- Uses Chroma for vector index and optional PostgreSQL for logging results.

Folders
- data/: Put your domain documents here (pdf/md/txt/csv)
  - tech/, market/, competitors/, scout/
- rag/: Loaders, vector index, prompts
- prompts/: Paste your own prompt files (see below)
- agents/: Minimal agents per stage
- graph/: LangGraph app entry
- db/: Optional PostgreSQL logger

Quickstart
1) Requirements (examples)
   pip install langchain langchain-openai langchain-community langgraph chromadb sqlalchemy psycopg2-binary python-dotenv sentence-transformers

2) .env (at repo root or system env)
   OPENAI_API_KEY=sk-...
   # Embeddings use HuggingFace (intfloat/multilingual-e5-base)
   POSTGRES_DSN=postgresql+psycopg2://user:pass@host:5432/dbname  # optional
   # Or individual vars: POSTGRES_HOST, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_PORT

3) Put a few files under data/* and optionally add prompts under prompts/ then run:
   # Bash
   python SCM/invest-agent/graph/app.py

   # PowerShell
   python .\SCM\invest-agent\graph\app.py

Notes
- Prompts: drop files into `SCM/invest-agent/prompts/` to override defaults
  - `startup_search.system.md`, `tech_summary.system.md`, `market_eval.system.md`, `competitor_analysis.system.md`
  - `decision.system.md` (optional), `report.template.md` (optional), `project_readme.system.md` (optional)
- DB flow (auto):
  1) startup_search writes (name, tech_raw) via upsert
  2) tech_summary reads from DB and writes tech_summary
  3) market_eval/competitor_analysis read from DB context and write their fields
  4) investment_decision uses all DB fields and writes decision/score/rationale
- If decision == hold, missing info terms are appended to query and the graph loops back to startup_search.
- If decision == recommend/invest, files are written:
  - `SCM/invest-agent/outputs/investment_report.md` (Investment Brief)
  - `SCM/invest-agent/outputs/investment_report.docx` when `python-docx` installed
  - `SCM/invest-agent/outputs/README.md` (Project run summary via LLM)
- If decision == pass, the graph ends without writing files.

Shell one-liners
- Bash
  - export OPENAI_API_KEY=sk-...; export POSTGRES_DSN=postgresql+psycopg2://user:pass@host:5432/db; python SCM/invest-agent/graph/app.py
- PowerShell
  - $env:OPENAI_API_KEY="sk-..."; $env:POSTGRES_DSN="postgresql+psycopg2://user:pass@host:5432/db"; python .\SCM\invest-agent\graph\app.py
