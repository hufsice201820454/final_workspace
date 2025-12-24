############################################################################################################################
# 파일 이름: rag_oop.py
# 작성자: 이광호
# 사용 라이브러리: langchain langchain-core python-dotenv langchain-openai 
# 사용 언어: Python (버전 : python 3.11.7)
# 실행 환경: .practice(.venv 가상환경)
# 작성 일자: 2025/09/29
# 코드 목적: VectorDB끼리의 결과 값 비교, Query 유사도 측정 결과 반환
# 함수 기능
#   1. langchain_exec
#       1) print_template: Prompt 출력 예시
#       2) ChatPromptTemplate_example: ChatPromptTemplate 사용 예시
#       3) FewShotPromptTemplate_example: FewShotPromptTemplate 사용 예시
#       4) PDFdocument_load_and_split: PDF 문서 로드 및 청크 분할
#       5) TEXTdocument_load_and_split: TEXT 문서 로드 및 청크 분할
#       6) setup_logger: 로거 설정
#       7) FAISS_DB_generation: FAISS 벡터 DB 생성 및 유사도 검색
#       8) main: 메인 함수 - 환경 변수 로드, 로거 설정, LLM 초기화, 사용자 입력 처리 및 1~7 함수 호출 및 결과 반환
#   2. rag_oop.py
#       1) class RAGPipelineBase: 메모리(채팅 로그 저장), LLM, Retriver, Chain, VectorStore를 기본적으로 저장 / 그 후 log파일 형식 지정 및 cos유사도 함수 지정
#       2) class FAISSRAGPipeline(RAGPipelineBase): 1) 을 상속 받은 후 FAISS기반의 RAG_pipeline 생성
#       3) class CHROMARAGPipeline(RAGPipelineBase): 1) 을 상속 받은 후 CHROMA 기반의 RAG_pipeline 생성 단, langchain_exec에서 BUILD_RETRIEVER 함수가 FAISS로 고정 되어 있어 동일 비교 위해
#          MultiQuery Retriever는 따로 추가 
#       4) RAGComparator: 각 DB별 유사도 검색 결과 및 LLM 답변 출력
# 버전: v1.0
# 변경 사항: X
# 테스트 결과
#   1. mypy 결과: 
#       C:\workspace\.practice\Lib\site-packages\langchain_openai\chat_models\base.py: note: "ChatOpenAI" defined here
#       Found 1 error in 1 file (checked 1 source file) -> CHATOPENAI를 불러오다보니 타입을 못찾는 오류 발생 #type: ignore 추가
#   2. timeit 결과: langchain_exec.py 참조
#   3. memory_profiler 결과: lang_chain exec.py 참조
############################################################################################################################
import os
import time
from typing import Any, Dict, List
from dotenv import load_dotenv
from langchain_exec import (  
    PDFdocument_load_and_split,
    TEXTdocument_load_and_split,
    RETRIEVER_BUILD,
    CHAIN_BUILD,
    setup_logger,
)
from langchain_openai import ChatOpenAI, OpenAIEmbeddings # type: ignore
from langchain.memory import ConversationBufferMemory
from langchain_community.vectorstores import FAISS
from langchain_community.vectorstores import Chroma
from langchain.retrievers.multi_query import MultiQueryRetriever

class RAGPipelineBase:
    def __init__(self, *, llm, memory, embeddings, chunks: List):
        self.llm = llm
        self.memory = memory
        self.embeddings = embeddings
        self.chunks = chunks
        self.retriever = None
        self.chain = None
        self.vectorstore = None  # 유사도 검색(로그 출력)용

    def build(self):
        raise NotImplementedError

    def get_answer(self, question: str) -> Dict[str, Any]:
        if self.chain is None:
            raise RuntimeError("chain is not built. call .build() first.")
        t0 = time.perf_counter()
        answer = self.chain.invoke(question)
        took = time.perf_counter() - t0
        ctx_docs: List[str] = []
        try:
            docs = self.retriever.get_relevant_documents(question) if self.retriever else []
            ctx_docs = [getattr(d, "page_content", "") for d in docs]
        except Exception:
            pass
        return {"answer": answer, "latency_s": took, "contexts": ctx_docs}

    def cos_similarity(self, logger, question: str, top_k: int = 5, label: str = ""):
        if self.vectorstore is None:
            return
        results = self.vectorstore.similarity_search(question, k=top_k)
        head = f"=== 검색 질의: {question}에 대한 {label} 유사도 결과 ==="
        logger.info(head)
        logger.info(f"유사도 상위 {len(results)}개 문서 청크:")
        for i, doc in enumerate(results):
            logger.info(f"Document {i+1}:\n{doc.page_content}\n")
        logger.info(f"{label} generation and Similarity Search complete.\n")


class FAISSRAGPipeline(RAGPipelineBase):
    def build(self):
        self.vectorstore = FAISS.from_documents(self.chunks, self.embeddings)
        self.retriever = RETRIEVER_BUILD(self.chunks, self.llm, self.embeddings)
        self.chain = CHAIN_BUILD(self.llm, self.retriever, self.memory)
        return self


class ChromaRAGPipeline(RAGPipelineBase):
    def build(self, llm):
        self.vectorstore = Chroma.from_documents(self.chunks, self.embeddings)
        self.retriever = self.vectorstore.as_retriever()
        self.retriever = MultiQueryRetriever.from_llm(retriever=self.retriever, llm=llm)
        self.chain = CHAIN_BUILD(self.llm, self.retriever, self.memory)
        return self


class RAGComparator:
    def __init__(self, faiss_pipeline: FAISSRAGPipeline, chroma_pipeline: ChromaRAGPipeline, logger):
        self.faiss = faiss_pipeline
        self.chroma = chroma_pipeline
        self.logger = logger

    def run(self, question: str, top_k: int = 5) -> Dict[str, Any]:
        self.faiss.cos_similarity(self.logger, question, top_k=top_k, label="FAISS_DB")
        self.chroma.cos_similarity(self.logger, question, top_k=top_k, label="CHROMA_DB")

        faiss_out = self.faiss.get_answer(question)
        chroma_out = self.chroma.get_answer(question)
        return {
            "question": question,
            "faiss": faiss_out,
            "chroma": chroma_out,
        }

if __name__ == "__main__":
    load_dotenv()
    FILENAME = os.path.basename(__file__)
    APP_NAME = os.getenv("APP_NAME", "MyApp")
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "VectorDB_comparison.log")
    LOG_FORMAT = f"%(asctime)s - [{FILENAME}] - [%(levelname)s] - [%(funcName)s] - [%(name)s] - %(message)s"
    import logging as _logging
    LEVEL = getattr(_logging, LOG_LEVEL, _logging.INFO)
    logger = setup_logger(APP_NAME, LEVEL, LOG_PATH, LOG_FORMAT)

    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    PDF_PATH = os.getenv("PDF_PATH")
    TEXT_PATH = os.getenv("TEXT_PATH")

    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0, openai_api_key=OPENAI_API_KEY)
    embeddings = OpenAIEmbeddings(model="text-embedding-3-small")
    memory = ConversationBufferMemory(return_messages=True, memory_key="chat_history")
    pdf_chunks = PDFdocument_load_and_split(PDF_PATH, logger)
    text_chunks = TEXTdocument_load_and_split(TEXT_PATH, logger)
    all_chunks = pdf_chunks + text_chunks

    faiss_pipe = FAISSRAGPipeline(llm=llm, memory=memory, embeddings=embeddings, chunks=all_chunks).build()
    chroma_pipe = ChromaRAGPipeline(llm=llm, memory=memory, embeddings=embeddings, chunks=all_chunks).build(llm)

    comparator = RAGComparator(faiss_pipe, chroma_pipe, logger)
    question = "생성형 AI는 무엇인가?"
    result = comparator.run(question, top_k=5)

    logger.info("=== RAG 비교 결과 (LLM 답변 & 레이턴시) ===")
    logger.info(f"질문: {result['question']}")
    logger.info(f"[FAISS]  latency={result['faiss']['latency_s']:.3f}s\n{result['faiss']['answer']}\n")
    logger.info(f"[Chroma] latency={result['chroma']['latency_s']:.3f}s\n{result['chroma']['answer']}\n")
