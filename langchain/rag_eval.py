# rag_eval.py
import os
import sys
import time
from typing import Any, Dict, List, Tuple

from dotenv import load_dotenv
from datasets import Dataset
from ragas import evaluate
from ragas.metrics import faithfulness, answer_relevancy, context_precision, context_recall

# --- 기존 코드 재사용 (원본 수정 금지) ---
from langchain_exec import (
    PDFdocument_load_and_split,
    TEXTdocument_load_and_split,
    setup_logger,
)
from langchain_openai import ChatOpenAI, OpenAIEmbeddings # type: ignore
from langchain.memory import ConversationBufferMemory
try:
    from rag_oop import FaissRAG, ChromaRAG
except Exception:
    from rag_oop import FAISSRAGPipeline, ChromaRAGPipeline
    FaissRAG = FAISSRAGPipeline  # type: ignore
    ChromaRAG = ChromaRAGPipeline  # type: ignore


def _safe_fetch_contexts(rag_obj: Any, question: str, top_k: int = 5) -> List[str]:
    """rag_obj.retriever를 통해 안전하게 컨텍스트를 가져온다."""
    docs = []
    if getattr(rag_obj, "retriever", None) is None:
        return []
    try:
        docs = rag_obj.retriever.invoke(question)
    except Exception:
        try:
            docs = rag_obj.retriever.get_relevant_documents(question)  
        except Exception:
            docs = []
    docs = docs[:top_k]
    out = []
    for d in docs:
        out.append(getattr(d, "page_content", str(d)) or "")
    return out


def _safe_get_answer(rag_obj: Any, question: str) -> str:
    """rag_obj.get_answer() 또는 chain.invoke() 경유로 안전하게 답변을 받아온다."""
    try:
        res = rag_obj.get_answer(question)
        if isinstance(res, dict) and "answer" in res:
            return str(res["answer"])
        return str(res)
    except Exception:
        chain = getattr(rag_obj, "chain", None)
        if chain is None:
            raise RuntimeError("RAG chain is not built. Call .build() first.")
        return str(chain.invoke(question))


def run_pipeline_and_collect(rag_obj: Any, qa_rows: List[Dict[str, str]], top_k: int = 5) -> List[Dict[str, Any]]:
    """RAG 파이프라인에서 (question -> answer, contexts) 수집하여 RAGAS 입력 형식으로 변환."""
    rows = []
    for item in qa_rows:
        q = item["question"]
        gt = item["ground_truth"]
        ans = _safe_get_answer(rag_obj, q)
        ctxs = _safe_fetch_contexts(rag_obj, q, top_k=top_k)
        rows.append(
            {
                "question": q,
                "answer": ans,
                "contexts": ctxs,
                "ground_truth": gt,
            }
        )
    return rows


def main():
    load_dotenv()
    FILENAME = os.path.basename(__file__)
    APP_NAME = os.getenv("APP_NAME", "MyApp")
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval.log")
    LOG_FORMAT = f"%(asctime)s - [{FILENAME}] - [%(levelname)s] - [%(funcName)s] - [%(name)s] - %(message)s"

    import logging as _logging
    LEVEL = getattr(_logging, LOG_LEVEL, _logging.INFO)
    logger = setup_logger(APP_NAME, LEVEL, LOG_PATH, LOG_FORMAT)

    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    if not OPENAI_API_KEY:
        logger.error("OPENAI_API_KEY가 설정되어 있지 않습니다. .env에 키를 설정하세요.")
        sys.exit(1)

    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0, openai_api_key=OPENAI_API_KEY)
    emb = OpenAIEmbeddings(model="text-embedding-3-small")
    memory = ConversationBufferMemory(return_messages=True, memory_key="chat_history")

    PDF_PATH = os.getenv("PDF_PATH")
    TEXT_PATH = os.getenv("TEXT_PATH")
    if not PDF_PATH or not os.path.exists(PDF_PATH):
        logger.error(f"PDF_PATH가 유효하지 않습니다: {PDF_PATH}")
        sys.exit(1)
    if not TEXT_PATH or not os.path.exists(TEXT_PATH):
        logger.error(f"TEXT_PATH가 유효하지 않습니다: {TEXT_PATH}")
        sys.exit(1)

    logger.info("코퍼스 로딩 시작 (PDF / TEXT)")
    pdf_chunks = PDFdocument_load_and_split(PDF_PATH, logger)
    text_chunks = TEXTdocument_load_and_split(TEXT_PATH, logger)
    chunks = pdf_chunks + text_chunks
    logger.info(f"코퍼스 로딩 완료: 총 청크 {len(chunks)}")

    logger.info("FAISS / Chroma 파이프라인 빌드 시작")
    try:
        faiss_rag = FaissRAG(llm=llm, memory=memory, embeddings=embeddings if (embeddings := emb) else emb, chunks=chunks).build()  # noqa: E731
    except TypeError:
        faiss_rag = FaissRAG(llm, memory, emb, chunks).build()

    try:
        chroma_rag = ChromaRAG(llm=llm, memory=memory, embeddings=emb, chunks=chunks).build(llm)
    except TypeError:
        chroma_rag = ChromaRAG(llm, memory, emb, chunks).build(llm)

    logger.info("파이프라인 빌드 완료")

    EVAL_QA: List[Dict[str, str]] = [
        {
            "question": "생성형 AI는 무엇인가?",
            "ground_truth": "생성형 AI는 데이터에서 패턴을 학습해 새로운 텍스트나 이미지를 생성하는 기술로, 연구 전주기에서 가설 생성·실험 설계·분석을 지원한다.",
        },
    ]

    logger.info("FAISS 파이프라인 추론 및 컨텍스트 수집")
    faiss_rows = run_pipeline_and_collect(faiss_rag, EVAL_QA, top_k=5)
    faiss_ds = Dataset.from_list(faiss_rows)

    logger.info("Chroma 파이프라인 추론 및 컨텍스트 수집")
    chroma_rows = run_pipeline_and_collect(chroma_rag, EVAL_QA, top_k=5)
    chroma_ds = Dataset.from_list(chroma_rows)

    # 6) RAGAS 평가
    metrics = [faithfulness, answer_relevancy, context_precision, context_recall]

    logger.info("RAGAS 평가 시작 (FAISS)")
    t0 = time.perf_counter()
    faiss_report = evaluate(faiss_ds, metrics=metrics)
    t1 = time.perf_counter()

    logger.info("RAGAS 평가 시작 (Chroma)")
    t2 = time.perf_counter()
    chroma_report = evaluate(chroma_ds, metrics=metrics)
    t3 = time.perf_counter()

    # 7) 결과 출력
    logger.info("\n=== RAGAS: FAISS ===")
    logger.info(faiss_report)
    logger.info(f"(평가 소요: {t1 - t0:.2f}s)")

    logger.info("\n=== RAGAS: Chroma ===")
    logger.info(chroma_report)
    logger.info(f"(평가 소요: {t3 - t2:.2f}s)")

    logger.info("RAGAS 평가 완료")


if __name__ == "__main__":
    main()
