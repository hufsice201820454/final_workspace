Merged Investment Agent (LangGraph + RAG)

Overview
- Merged from two sources:
  - aiagent_prac: market/competitor analysis with chart generation utilities
  - invest-agent: end-to-end LangGraph pipeline (scout → tech → market → competitor → decision → report) with local RAG and optional PostgreSQL logging
- LLM: ChatOpenAI only (controlled via environment). Embeddings use HuggingFace (sentence-transformers) for local vector index.

Folder Structure
- graph/: LangGraph app entry
- agents/: Stage-specific agents (ChatOpenAI only)
- rag/: Lightweight loaders + Chroma vector index (HuggingFace embeddings)
- db/: Optional PostgreSQL helper
- utils/: Chart utilities (optional), parsing helpers
- data/: Put your domain files here (scout/tech/market/competitors)
- outputs/: Generated report(s) and optional charts

Quickstart
1) Install
   pip install langchain langchain-openai langchain-community langgraph chromadb sqlalchemy psycopg2-binary python-dotenv sentence-transformers matplotlib koreanize-matplotlib

2) Env (.env managed by you)
   OPENAI_API_KEY=sk-...
   OPENAI_MODEL=gpt-4o-mini
   # Optional DB
   # POSTGRES_DSN=postgresql+psycopg2://user:pass@host:5432/dbname

3) Put a few files under data/* and run
   python merged_agent/graph/app.py

Notes
- LLM calls: ChatOpenAI only.
- Embeddings: HuggingFace intfloat/multilingual-e5-base (not an LLM). First run may download model.
- Charts: Market agent attempts to parse year-size pairs from retrieved docs and saves charts under outputs/charts. If matplotlib or fonts are missing, it skips chart generation gracefully.
