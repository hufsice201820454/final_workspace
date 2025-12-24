############################################################################################################################
# 파일 이름: langchain_exec.py
# 작성자: 이광호
# 사용 라이브러리: langchain langchain-core python-dotenv langchain-openai 
# 사용 언어: Python (버전 : python 3.11.7)
# 실행 환경: .practice(.venv 가상환경)
# 작성 일자: 2025/09/25
# 코드 목적: langchain 프롬프트 템플릿 및 체인 실습, DocumentLoader, TextSplitter실습
# 함수 기능
#  1) print_template: Prompt 출력 예시
#  2) ChatPromptTemplate_example: ChatPromptTemplate 사용 예시
#  3) FewShotPromptTemplate_example: FewShotPromptTemplate 사용 예시
#  4) PDFdocument_load_and_split: PDF 문서 로드 및 청크 분할
#  5) TEXTdocument_load_and_split: TEXT 문서 로드 및 청크 분할
#  6) setup_logger: 로거 설정
#  7) FAISS_DB_generation: FAISS 벡터 DB 생성 및 유사도 검색
#  8) main: 메인 함수 - 환경 변수 로드, 로거 설정, LLM 초기화, 사용자 입력 처리 및 1~7 함수 호출 및 결과 반환
# 버전: v1.0
# 변경 사항: X
# 테스트 결과
#   1. mypy 결과: 
#       (.practice) PS C:\workspace\langchain> mypy .\prompt_exec.py
#       Success: no issues found in 1 source file
#   2. timeit 결과: 
#       - print_template: 0.001569초
#       - ChatPromptTemplate_example: 5.849712초  
#       - FewShotPromptTemplate_example: 4.663864초  
#       - PDFdocument_load_and_split: 19.651544초 (문서 길이에 따라 다름)
#       - TEXTdocument_load_and_split: 0.015213초 (문서 길이에 따라 다름)
#       - FAISS_DB_generation: 2.539413초 (문서 청크 개수에 따라 다름)
#   3. memory_profiler 결과: 
#       Line #    Mem usage    Increment  Occurrences   Line Contents
#       =============================================================
#           52    274.3 MiB    274.3 MiB           1       @wraps(func)
#           53                                             def wrapper(*args, **kwargs):
#           54    274.3 MiB      0.0 MiB           1           start = time.perf_counter()
#           55    274.3 MiB      0.0 MiB           1           result = func(*args, **kwargs)
#           56    274.3 MiB      0.0 MiB           1           end = time.perf_counter()
#           57    274.3 MiB      0.0 MiB           1           print(f"{func.__name__} 실행 시간: {end - start:.6f}초")
#           58
#           59    274.3 MiB      0.0 MiB           1           return result
#
#       FAISS_DB_generation 실행 시간: 2.539413초
#       Filename: C:\workspace\langchain\langchain_exec.py
#
#       Line #    Mem usage    Increment  Occurrences   Line Contents
#       =============================================================
#           64    312.5 MiB    312.5 MiB           1       @wraps(func)
#           65                                             def wrapper(*args, **kwargs):
#           66    312.5 MiB      0.0 MiB           1           start = time.perf_counter()
#           67    327.6 MiB     15.1 MiB           1           result = func(*args, **kwargs)
#           68    327.6 MiB      0.0 MiB           1           end = time.perf_counter()
#           69    327.6 MiB      0.0 MiB           1           print(f"{func.__name__} 실행 시간: {end - start:.6f}초")
#           70
#           71    327.6 MiB      0.0 MiB           1           return result
############################################################################################################################

import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain.prompts import FewShotPromptTemplate, PromptTemplate
from langchain_core.prompts import PromptTemplate
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough, RunnableLambda
import logging
import time
from functools import wraps
from memory_profiler import profile # type: ignore
from langchain_community.document_loaders import TextLoader #from langchain_community.document_loaders import UnstructuredPDFLoader, TextLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from typing import List
from langchain_core.documents import Document
from langchain_community.vectorstores import FAISS
from langchain_openai import OpenAIEmbeddings
from langchain.retrievers.multi_query import MultiQueryRetriever
from operator import itemgetter
from langchain.memory import ConversationBufferMemory

def timeit_decorator(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        result = func(*args, **kwargs)
        end = time.perf_counter()
        print(f"{func.__name__} 실행 시간: {end - start:.6f}초")

        return result
    return wrapper

@profile
@timeit_decorator
def print_template(logger):
    logger.info("==== PromptTemplate Example ====")
    template = "{country}의 언어는 무엇입니까?" # template 정의
    prompt = PromptTemplate.from_template(template) # PromptTemplate 객체 정의 
    logger.info(f"PromptTemplate 객체: {prompt}")

@profile
@timeit_decorator
def ChatPromptTemplate_example(llm, logger, query: str):
    logger.info("==== ChatPromptTemplate Example ====")
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a historian"),
        ("human", "you have to explain about the question the following text into korean: {query}"),
    ])

    chain = (
        {"query": RunnablePassthrough()}
        | prompt
        | llm
        | StrOutputParser()
    )
    return chain.invoke(query)

@profile
@timeit_decorator
def FewShotPromptTemplate_example(llm, logger, query: str):
    logger.info("==== FewShotPromptTemplate Example ====")
    examples = [
        {
            "question": "LangChain이란 무엇인가요?",
            "answer": "LangChain은 LLM 기반 애플리케이션을 쉽게 만들 수 있도록 돕는 파이썬/JS 프레임워크입니다."
        },
        {
            "question": "FewShotPromptTemplate은 언제 사용하나요?",
            "answer": "LLM에게 원하는 답변 형식을 학습시키고 싶을 때 사용합니다. 예시를 몇 개 보여준 뒤, 새로운 입력에도 같은 스타일을 따르게 합니다."
        }
    ]

    example_prompt = PromptTemplate( # 2. 예시를 어떻게 표현할지 템플릿 작성
        input_variables=["question", "answer"],
        template="Q: {question}\nA: {answer}\n"
    )

    few_shot_prompt = FewShotPromptTemplate( # 3. FewShotPromptTemplate 생성
        examples=examples,                   # 예시 데이터
        example_prompt=example_prompt,       # 예시 템플릿
        suffix="Q: {user_question}\nA:",     # 사용자 입력 후 답변 자리
        input_variables=["user_question"]
    )
    few_shot_prompt_str = few_shot_prompt.format(user_question=query)

    print(few_shot_prompt_str)

    chat_prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a AI Engineer"),
        ("human", "you have to explain about the question the following text into korean: {query}"),
        few_shot_prompt_str
    ])

    chain = (
        {"query": RunnablePassthrough()}
        | chat_prompt
        | llm
        | StrOutputParser()
    )
    return chain.invoke(query)

@profile
@timeit_decorator
def PDFdocument_load_and_split(DOC_PATH: str, logger) -> List[Document]:
    if not DOC_PATH or not os.path.exists(DOC_PATH):
        logger.info(f"PDF 경로가 올바르지 않습니다: {DOC_PATH}")#error로 수정
        raise FileNotFoundError(f"PDF 경로가 올바르지 않습니다: {DOC_PATH}")
    try:
        from langchain_community.document_loaders import PyPDFLoader  # 내부 임포트로 외부 코드 변경 없이 대체
        loader = PyPDFLoader(DOC_PATH)
        documents = loader.load()
    except Exception as e:
        logger.info(f"PDF 로딩 실패: {e}")
        raise RuntimeError(
            f"PDF 로딩 실패: PyPDFLoader 에러={e!r}"
        )

    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100)
    texts = text_splitter.split_documents(documents)
    return texts

@profile
@timeit_decorator
def TEXTdocument_load_and_split(file_path: str, logger) -> List[Document]:
    encodings_to_try = ["utf-8", "utf-8-sig", "cp949"]
    last_err = None
    for enc in encodings_to_try:
        try:
            loader = TextLoader(file_path, encoding=enc)
            documents = loader.load()
            break
        except Exception as err:
            last_err = err
            logger.info("TEXT 로딩 실패 (인코딩: %s): %s", enc, last_err)
    else:
        logger.info(f"TEXT 로딩 실패: 모든 인코딩 시도 실패: {last_err!r}")
        raise RuntimeError(f"TEXT 로딩 실패: {last_err!r}")

    text_spliter = RecursiveCharacterTextSplitter(chunk_size=100, chunk_overlap=30)
    texts = text_spliter.split_documents(documents)
    return texts

@profile
@timeit_decorator
def FAISS_DB_generation(embeddings, chunks: List[Document], query, logger):
    logger.info("Vector DB 생성을 시작합니다.")
    db = FAISS.from_documents(documents=chunks, embedding=embeddings) #기본적으로 메모리 DB라 FAISS같은 경우 local에 저장했다가, 끄면 삭제됨
    results = db.similarity_search(query, k=5) #유사도 기반 k = 5개 찾는 함수
    return results # 결과 반환

def setup_logger(app_name: str, level: int, log_path: str, fmt: str) -> logging.Logger: # StreamHandler, FileHandler 설정
    logger = logging.getLogger(app_name)
    logger.setLevel(level)
    logger.handlers.clear()
    logger.propagate = False

    formatter = logging.Formatter(fmt, datefmt="%Y-%m-%d %H:%M:%S")

    for h in (logging.StreamHandler(), logging.FileHandler(log_path, encoding="utf-8")):
        h.setLevel(level)
        h.setFormatter(formatter)
        logger.addHandler(h)

    return logger

@profile
@timeit_decorator
def RETRIEVER_BUILD(splitted_chunks, llm, embedding):
    vectorstore = FAISS.from_documents(splitted_chunks, embedding)
    retriver = vectorstore.as_retriever()
    multi_retriver = MultiQueryRetriever.from_llm(retriever=retriver, llm=llm)
    
    return multi_retriver

@profile
@timeit_decorator
def CHAIN_BUILD(llm, retriever, memory, top_k: int = 3):
    def _fetch_docs(q: str):
        try:
            return retriever.invoke(q)
        except Exception:
            return retriever.get_relevant_documents(q)

    def _build_context_from_dict(x: dict) -> str:
        q = x.get("question", "")
        docs = _fetch_docs(q) or []
        blocks = []
        for i, d in enumerate(docs[:top_k], 1):
            text = getattr(d, "page_content", str(d)) or ""
            blocks.append(f"[#{i}]\n{text}")
        return "\n\n".join(blocks)

    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a helpful AI Engineer assistant. Use only the provided context to answer. If the answer is not grounded in the context, reply with '근거 부족'."),
        ("human", "질문: {question}\n\n[문맥]\n{context}\n\n규칙:\n- 한국어로 3~6문장으로 핵심만 답하라.")
    ])

    chain = (
        {"question": RunnablePassthrough()}  # 문자열 입력 -> {"question": "..."} 로 매핑
        | RunnablePassthrough.assign(
            chat_history=RunnableLambda(lambda x: memory.load_memory_variables(x).get("chat_history", "")),
            context=RunnableLambda(_build_context_from_dict),
        )
        | prompt
        | llm
        | StrOutputParser()
    )
    return chain

def main():
    load_dotenv()
    FILENAME = os.path.basename(__file__) 
    APP_NAME = os.getenv("APP_NAME", "MyApp")
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FORMAT = f"%(asctime)s - [{FILENAME}] - [%(levelname)s] - [%(funcName)s] - [%(name)s] - %(message)s"
    LEVEL = getattr(logging, LOG_LEVEL, logging.INFO)
    LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.log") # app.log 파일 경로 (main.py 실행 폴더 기준)
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    PDF_PATH = os.getenv("PDF_PATH")
    TEXT_PATH = os.getenv("TEXT_PATH")
    MEMORY = ConversationBufferMemory(return_messages = True, memory_key = "chat_history")
    embeddings = OpenAIEmbeddings(model="text-embedding-3-small") # OpenAIEmbeddings 초기화
    logger = setup_logger(APP_NAME, LEVEL, LOG_PATH, LOG_FORMAT)
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0, openai_api_key=OPENAI_API_KEY)

    query = "생성형 AI는 무엇인가?"
    print_template(logger)
    chat_result = ChatPromptTemplate_example(llm, logger, query)
    few_result = FewShotPromptTemplate_example(llm, logger, query)
    pdf_chunks = PDFdocument_load_and_split(PDF_PATH, logger)
    text_chunks = TEXTdocument_load_and_split(TEXT_PATH, logger)

    logger.info("Start FAISS DB generation...\n")
    embedded_query = embeddings.embed_query(query)
    logger.info(f"Embedded Query: {embedded_query[:5]}... (총 {len(embedded_query)}차원)\n")
    logger.info("Finished FAISSDB generation...")
    all_chunks = pdf_chunks + text_chunks
    FAISSDB_result = FAISS_DB_generation(embeddings, all_chunks, query, logger) 
    #FAISSDB_pdf = FAISS_DB_generation(embeddings, pdf_chunks) 
    #FAISSDB_text = FAISS_DB_generation(embeddings, text_chunks)

    logger.info("LANGCHAIN WILL BE START\n")
    logger.info("=== RETRIEVER 생성(MultiQuery) ===")
    final_retriever = RETRIEVER_BUILD(all_chunks, llm, embeddings)
    logger.info("=== CHAIN 생성(MEMORY RUNNABLE) ===")
    final_chain = CHAIN_BUILD(llm, final_retriever, MEMORY)

    logger.info("==== Final Results ====")
    logger.info(f"=== 검색 질의: {query}에 대한 FAISS_DB 유사도 결과 ===") 
    logger.info(f"유사도 상위 {len(FAISSDB_result)}개 문서 청크:") 
    for i, doc in enumerate(FAISSDB_result): 
        logger.info(f"Document {i+1}:\n{doc.page_content}\n") 
    logger.info("FAISS DB generation and Similarity Search complete.\n")
    logger.info(f"ChatPromptTemplate Result:\n{chat_result}\n\n")
    logger.info(f"FewShotPromptTemplate Result:\n{few_result}\n\n")
    logger.info(f"PDF Document Chunks: {len(pdf_chunks)}\n")
    for i, doc in enumerate(pdf_chunks[:3]):
        logger.info(f"Document {i+1}:\n{doc.page_content}\n")
    logger.info(f"TEXT Document Chunks: {len(text_chunks)}\n")
    for i, doc in enumerate(text_chunks[:3]):
        logger.info(f"Document {i+1}:\n{doc.page_content}\n")  
    logger.info(f"=== 검색 질의: {query}에 대한 LLM답변 ===\n")
    result = final_chain.invoke(query)
    logger.info(result)
    query2 = "방금 질문에 대한 추가 설명을 질문을 포함해서 해주세요."
    logger.info(f"=== 검색 질의: {query2}에 대한 LLM답변 ===\n")
    result2 = final_chain.invoke(query2)
    logger.info(result2)
    logger.info("==== End ====")


if __name__ == "__main__":
    main()