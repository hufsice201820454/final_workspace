# 사람인 IT 채용공고 Agentic Crawler

LangGraph + AutoScraper + Ollama를 사용한 자율적 크롤링 시스템

## 🏗️ 시스템 아키텍처

### 핵심 구성 요소

```
┌─────────────────────────────────────────────────────────┐
│                   Agentic Crawler                       │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  ┌──────────┐     ┌──────────┐     ┌──────────┐      │
│  │  State   │────▶│LangGraph │────▶│  Nodes   │      │
│  │  Manager │     │  Engine  │     │ Pipeline │      │
│  └──────────┘     └──────────┘     └──────────┘      │
│       │                 │                 │           │
│       ▼                 ▼                 ▼           │
│  ┌──────────┐     ┌──────────┐     ┌──────────┐      │
│  │AutoScraper│    │  Ollama  │     │BeautifulSoup│  │
│  │  (패턴학습)│    │  (LLM)   │     │  (파싱)  │      │
│  └──────────┘     └──────────┘     └──────────┘      │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

## 🔄 LangGraph 워크플로우

### State Graph 구조

```
     ┌─────────┐
     │  START  │
     └────┬────┘
          │
          ▼
    ┌──────────┐
    │  scrape  │ ◀──┐
    │ (수집)    │    │
    └────┬─────┘    │
         │          │
         ▼          │
  ┌─────────────┐   │
  │agent_decide │   │
  │ (의사결정)   │   │
  └──────┬──────┘   │
         │          │
    ┌────┴────┬─────┴────┐
    │         │          │
    ▼         ▼          ▼
┌────────┐ ┌──────┐ ┌─────────┐
│analyze │ │ save │ │continue │
│(분석)  │ │(저장)│ │(계속)   │
└────┬───┘ └──┬───┘ └────┬────┘
     │        │          │
     └────────┴──────────┘
              │
              ▼
          ┌───────┐
          │  END  │
          └───────┘
```

## 📊 State 정의

```python
class CrawlerState(TypedDict):
    html_files: List[str]        # 크롤링할 파일 리스트
    current_file_idx: int         # 현재 처리 중인 파일 인덱스
    job_listings: List[Dict]      # 수집한 채용공고 (누적)
    detail_urls: List[str]        # 상세 페이지 URL
    action: str                   # 다음 행동 결정
    error_log: List[str]          # 에러 로그 (누적)
    iteration: int                # 반복 횟수
```

## 🎯 노드 (Nodes)

### 1. **scrape** - 데이터 수집
```python
def scrape_html_file(state: CrawlerState) -> CrawlerState:
    # HTML 파일에서 채용공고 추출
    # BeautifulSoup으로 파싱
    # 회사명, 제목, 마감일, 경력, 위치 추출
```

**출력:**
- 수집한 채용공고 리스트
- 상세 페이지 URL
- 업데이트된 파일 인덱스

### 2. **agent_decide** - AI 의사결정
```python
def agent_decide(state: CrawlerState) -> CrawlerState:
    # Ollama LLM을 사용한 지능적 결정
    # 규칙 기반 백업 (LLM 실패 시)
```

**의사결정 로직:**
- **continue**: 다음 파일 계속 처리
- **analyze**: 수집한 데이터 분석
- **save**: 데이터 저장 후 종료

**LLM 프롬프트 예시:**
```
현재 상태:
- 수집한 채용공고: 5개
- 처리한 파일: 1/3
- 에러 수: 0개

다음 행동을 추천해주세요.
→ {"action": "continue", "reason": "아직 2개 파일 남음"}
```

### 3. **analyze** - 데이터 분석
```python
def analyze_data(state: CrawlerState) -> CrawlerState:
    # 경력별 분포 계산
    # 지역별 분포 계산
    # 통계 출력
```

**분석 항목:**
- 경력별 채용공고 수
- 지역별 채용공고 수
- 상위 채용 기업

### 4. **save** - 결과 저장
```python
def save_results(state: CrawlerState) -> CrawlerState:
    # JSON 파일로 저장
    # 메타데이터, 통계, 채용공고, 에러 로그 포함
```

## 🚀 실행 방법

### 1. 의존성 설치
```bash
pip install langgraph langchain langchain-community \
    langchain-ollama autoscraper selenium \
    requests beautifulsoup4 --break-system-packages
```

### 2. Ollama 설치 및 실행 (선택사항)
```bash
# Ollama 설치
curl -fsSL https://ollama.com/install.sh | sh

# 모델 다운로드
ollama pull llama3.2

# Ollama 서버 실행
ollama serve
```

### 3. 크롤러 실행
```bash
python saramin_crawler_demo.py
```

## 📁 출력 파일 구조

```json
{
  "metadata": {
    "total_jobs": 10,
    "files_processed": 1,
    "iterations": 1,
    "errors_count": 0
  },
  "statistics": {
    "by_experience": {
      "신입·경력": 6,
      "경력 2년↑": 2
    },
    "by_location": {
      "서울 강남구": 2,
      "서울 마포구": 2
    },
    "top_companies": {
      "베스트테크": 2
    }
  },
  "jobs": [
    {
      "company": "베스트테크",
      "title": "웹 개발자",
      "deadline": "D-2",
      "experience": "신입·경력",
      "location": "서울 강남구",
      "detail_url": "https://...",
      "skills": ["Python", "React"],
      "job_category": ["백엔드", "웹개발"]
    }
  ],
  "errors": []
}
```

## 🤖 Agentic 특징

### 1. **자율적 의사결정**
- LLM이 현재 상태를 분석하여 다음 행동 결정
- 규칙 기반 백업으로 안정성 보장

### 2. **상태 관리**
- LangGraph의 State 패턴으로 일관된 상태 유지
- Annotated를 통한 누적 데이터 관리

### 3. **동적 라우팅**
- Conditional Edges로 동적 경로 결정
- Agent의 결정에 따라 워크플로우 변경

### 4. **에러 핸들링**
- 각 노드에서 에러 캡처
- 에러 로그 누적 및 저장

## 🔧 확장 가능성

### 실제 웹 크롤링으로 확장
```python
# requests 대신 selenium 사용
from selenium import webdriver

def scrape_with_selenium(url):
    driver = webdriver.Chrome()
    driver.get(url)
    # iframe 처리
    driver.switch_to.frame("iframe_id")
    html = driver.page_source
    driver.quit()
    return html
```

### AutoScraper 패턴 학습
```python
from autoscraper import AutoScraper

scraper = AutoScraper()
wanted_list = ["Python", "Django", "React"]
scraper.build(url, wanted_list)
scraper.save("skill_patterns")
```

### 다중 페이지 크롤링
```python
for page in range(1, max_pages + 1):
    url = f"{base_url}?page={page}"
    scrape_page(url)
    time.sleep(1)  # Rate limiting
```

## 📈 성능 최적화

### 1. **병렬 처리**
```python
from concurrent.futures import ThreadPoolExecutor

with ThreadPoolExecutor(max_workers=5) as executor:
    results = executor.map(scrape_detail, detail_urls)
```

### 2. **캐싱**
```python
from functools import lru_cache

@lru_cache(maxsize=100)
def fetch_page(url):
    return requests.get(url)
```

### 3. **Rate Limiting**
```python
import time
from ratelimit import limits

@limits(calls=10, period=60)
def scrape_page(url):
    return requests.get(url)
```

## 🔍 디버깅

### LangGraph 시각화
```python
from langgraph.graph import StateGraph

graph = create_crawler_graph()
graph.get_graph().print_ascii()
```

### 로그 레벨 조정
```python
import logging

logging.basicConfig(level=logging.DEBUG)
```

## 📝 주요 차이점: 일반 크롤러 vs Agentic 크롤러

| 항목 | 일반 크롤러 | Agentic 크롤러 |
|------|-----------|--------------|
| 실행 흐름 | 고정된 순차 실행 | 동적 의사결정 |
| 에러 처리 | try-except | Agent가 판단 |
| 확장성 | 하드코딩 필요 | 상태 기반 자동 |
| 지능성 | 규칙 기반 | LLM 기반 |
| 유지보수 | 코드 수정 필요 | 프롬프트 조정 |

## 🎓 학습 포인트

1. **LangGraph 구조 이해**
   - StateGraph와 노드 개념
   - Conditional Edges를 통한 동적 라우팅

2. **Agentic 패턴**
   - LLM을 의사결정에 활용
   - 규칙 기반 백업 전략

3. **상태 관리**
   - TypedDict를 통한 타입 안전성
   - Annotated를 통한 누적 데이터

4. **웹 크롤링 기초**
   - BeautifulSoup 파싱
   - CSS 선택자 활용

## 📚 참고 자료

- [LangGraph 공식 문서](https://python.langchain.com/docs/langgraph)
- [AutoScraper GitHub](https://github.com/alirezamika/autoscraper)
- [Ollama 공식 사이트](https://ollama.com)

## 🐛 Known Issues

1. **네트워크 제한**: 일부 환경에서 외부 URL 접근 제한
2. **Ollama 연결**: LLM 서버 실행 필요
3. **iframe 처리**: Selenium 필요

## 🔜 향후 개선 사항

- [ ] Selenium을 통한 iframe 크롤링
- [ ] Redis를 통한 분산 크롤링
- [ ] 실시간 대시보드 추가
- [ ] 스케줄러 통합 (APScheduler)
- [ ] 알림 기능 (이메일, 슬랙)
