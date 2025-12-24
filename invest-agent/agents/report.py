from pathlib import Path
from typing import Dict, Any

from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

from rag.prompts import report_template, project_readme_prompt


def write_report(
    verdict: str,
    score: int,
    rationale: str,
    tech: str,
    market: str,
    comp: str,
    actions: str,
    sources: list[str] | None,
    path: str = "outputs/investment_report.md",
) -> str:
    md = report_template().format(
        verdict=verdict,
        score=score,
        rationale=rationale,
        tech=tech,
        market=market,
        comp=comp,
        actions=(actions or "- (none)") if verdict == "hold" else "- (N/A)",
        sources="\n".join(f"- {s}" for s in (sources or ["local index"]))
    )
    # Append charts section if any images exist
    try:
        from pathlib import Path as _P
        charts_dir = _P("outputs/charts")
        if charts_dir.exists():
            imgs = sorted(charts_dir.glob("*.png"), key=lambda p: p.stat().st_mtime, reverse=False)
            if imgs:
                md += "\n\n## Charts\n\n"
                for im in imgs[:6]:
                    rel = charts_dir.name + "/" + im.name
                    md += f"![{im.stem}]({rel})\n\n"
    except Exception:
        pass
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(md, encoding="utf-8")
    return str(p)


def write_docx_report(
    verdict: str,
    score: int,
    rationale: str,
    tech: str,
    market: str,
    comp: str,
    actions: str,
    sources: list[str] | None,
    path: str = "outputs/investment_report.docx",
) -> str | None:
    try:
        from docx import Document  # type: ignore
    except Exception:
        return None
    doc = Document()
    doc.add_heading("Investment Brief", level=1)
    doc.add_heading("Verdict", level=2)
    doc.add_paragraph(f"{verdict} (Score {score})")
    doc.add_heading("Rationale", level=2)
    doc.add_paragraph(rationale)
    doc.add_heading("Tech Summary", level=2)
    doc.add_paragraph(tech)
    doc.add_heading("Market", level=2)
    doc.add_paragraph(market)
    doc.add_heading("Competitors", level=2)
    doc.add_paragraph(comp)
    # (Optional) Embed chart images if present
    try:
        from docx.shared import Inches  # type: ignore
        charts = list(Path("outputs/charts").glob("*.png"))
        if charts:
            doc.add_heading("Charts", level=2)
            for im in charts[:6]:
                try:
                    doc.add_picture(str(im), width=Inches(5.5))
                except Exception:
                    pass
    except Exception:
        pass
    doc.add_heading("Next Actions", level=2)
    doc.add_paragraph((actions or "- (none)") if verdict == "hold" else "- (N/A)")
    doc.add_heading("Sources", level=2)
    for s in (sources or ["local index"]):
        doc.add_paragraph(str(s))
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(p))
    return str(p)


def generate_project_readme_md(state: Dict[str, Any], model: str = "gpt-4o-mini") -> str:
    sys_prompt = project_readme_prompt()
    tmpl = ChatPromptTemplate.from_messages(
        [
            ("system", sys_prompt),
            (
                "human",
                """
Context:
- Domain: {domain}
- Query: {query}
- Target: {target}
- Verdict: {decision}
- Score: {score}

Tech Summary:
{tech}

Market:
{market}

Competitors:
{comp}
""",
            ),
        ]
    )
    llm = ChatOpenAI(model=model, temperature=0)
    return (tmpl | llm).invoke(state).content


def write_text(path: str, content: str) -> str:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return str(p)
