from pathlib import Path
from typing import List

from langchain_community.document_loaders import (
    TextLoader,
    CSVLoader,
    UnstructuredMarkdownLoader,
    PyPDFLoader,
)
from langchain_core.documents import Document


def _wrap_docs(path: str) -> List[Document]:
    p = Path(path)
    if not p.exists():
        return []
    if p.suffix.lower() in {".md"}:
        return UnstructuredMarkdownLoader(str(p)).load()
    if p.suffix.lower() in {".txt"}:
        return TextLoader(str(p), autodetect_encoding=True).load()
    if p.suffix.lower() in {".csv"}:
        return CSVLoader(str(p)).load()
    if p.suffix.lower() in {".pdf"}:
        return PyPDFLoader(str(p)).load()
    return []


def load_dir(path: str) -> List[Document]:
    out: List[Document] = []
    p = Path(path)
    if not p.exists():
        return []
    for f in p.rglob("*"):
        if f.is_file():
            out.extend(_wrap_docs(str(f)))
    return out

