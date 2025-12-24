from pathlib import Path
from typing import List, Optional


def write_text(path: str, text: str) -> str:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return str(p)


def write_report(
    verdict: str,
    score: int,
    rationale: str,
    tech: str,
    market: str,
    comp: str,
    actions: str,
    sources: List[str],
    path: str,
) -> str:
    md = [
        f"# Investment Brief",
        f"- Verdict: {verdict}",
        f"- Score: {score}",
        "",
        "## Rationale",
        rationale or "",
        "",
        "## Tech",
        tech or "",
        "",
        "## Market",
        market or "",
        "",
        "## Competitor",
        comp or "",
        "",
        "## Next Actions",
        actions or "",
        "",
        "## Sources",
        "\n".join(f"- {s}" for s in (sources or [])),
    ]
    return write_text(path, "\n".join(md))


def write_docx_report(**_kwargs) -> Optional[str]:
    try:
        from docx import Document  # type: ignore
    except Exception:
        return None
    # For brevity: generate a minimal docx from markdown fields
    path = _kwargs.get("path") or "outputs/investment_report.docx"
    doc = Document()
    doc.add_heading("Investment Brief", 0)
    doc.add_paragraph(f"Verdict: {_kwargs.get('verdict')}")
    doc.add_paragraph(f"Score: {_kwargs.get('score')}")
    doc.add_heading("Rationale", 1)
    doc.add_paragraph(_kwargs.get("rationale") or "")
    doc.add_heading("Tech", 1)
    doc.add_paragraph(_kwargs.get("tech") or "")
    doc.add_heading("Market", 1)
    doc.add_paragraph(_kwargs.get("market") or "")
    doc.add_heading("Competitor", 1)
    doc.add_paragraph(_kwargs.get("comp") or "")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    doc.save(path)
    return path


def generate_project_readme_md(s: dict) -> str:
    lines = [
        "# Run Summary",
        f"- Domain: {s.get('domain')}",
        f"- Query: {s.get('query')}",
        f"- Target: {s.get('target')}",
        f"- Verdict: {s.get('decision')}",
        f"- Score: {s.get('score')}",
        "",
        "## Sources",
        "\n".join(f"- {x}" for x in (s.get("sources") or [])),
    ]
    return "\n".join(lines)

