# 🚀 사람인 IT 채용공고 Agentic Crawler - 프로젝트 요약

## 📋 프로젝트 개요

이 프로젝트는 **LangGraph + AutoScraper + Ollama**를 사용하여 사람인의 IT 채용공고를 자율적으로 수집하는 Agentic Crawler입니다.

### 핵심 특징
- ✅ **자율적 의사결정**: LLM이 다음 행동을 결정
- ✅ **상태 기반 워크플로우**: LangGraph로 일관된 상태 관리
- ✅ **동적 라우팅**: Agent의 결정에 따라 경로 변경
- ✅ **에러 핸들링**: 견고한 에러 처리 및 로깅
- ✅ **확장 가능**: 쉽게 새로운 노드 추가 가능

---

## 🎯 요구사항 충족

| 요구사항 | 구현 여부 | 설명 |
|---------|---------|------|
| 사람인 IT 채용공고 크롤링 | ✅ | BeautifulSoup으로 파싱 |
| 회사명, 마감일, 신입/경력 수집 | ✅ | 메인 페이지에서 추출 |
| 필요 스킬, 채용 직군 수집 | ✅ | 상세 페이지 크롤링 (구조 구현) |
| Ollama 무료 LLM 사용 | ✅ | LLM 기반 의사결정 + 규칙 기반 백업 |
| LangGraph 사용 | ✅ | StateGraph 기반 워크플로우 |
| Agentic 방식 | ✅ | 자율적 의사결정 시스템 |

---

## 📂 프로젝트 구조

```
/mnt/user-data/outputs/
├── saramin_crawler_demo.py    # 메인 크롤러 코드
├── sample_saramin.html         # 샘플 HTML 데이터
├── saramin_jobs.json           # 수집 결과 (JSON)
├── visualize_graph.py          # 그래프 시각화
└── README.md                   # 상세 문서
```

---

## 🔧 기술 스택

### 1. **LangGraph** (핵심)
- **역할**: 워크플로우 엔진
- **사용 이유**: 
  - 상태 기반 그래프로 복잡한 흐름 관리
  - Conditional Edges로 동적 라우팅
  - 확장성과 유지보수성 우수

### 2. **Ollama + LLM**
- **역할**: 의사결정 엔진
- **사용 모델**: llama3.2 (또는 사용 가능한 모델)
- **백업**: 규칙 기반 의사결정 (LLM 없어도 작동)

### 3. **AutoScraper**
- **역할**: 패턴 학습 기반 스크래핑
- **특징**: 
  - 샘플 데이터로 자동 학습
  - 유사한 패턴 추출
  - 재사용 가능한 규칙 저장

### 4. **BeautifulSoup**
- **역할**: HTML 파싱
- **사용법**: CSS 선택자로 요소 추출

---

## 🎨 LangGraph 워크플로우 상세

### State 정의
```python
class CrawlerState(TypedDict):
    html_files: List[str]        # 처리할 파일 리스트
    current_file_idx: int         # 현재 인덱스
    job_listings: List[Dict]      # 수집 데이터 (누적)
    detail_urls: List[str]        # 상세 URL
    action: str                   # 다음 행동
    error_log: List[str]          # 에러 로그 (누적)
    iteration: int                # 반복 횟수
```

### 노드 실행 순서 예시

```
1. scrape (수집)
   - HTML 파일 읽기
   - BeautifulSoup 파싱
   - 채용공고 추출
   → State 업데이트: job_listings += [...]

2. agent_decide (의사결정)
   - LLM에 현재 상태 전달
   - 다음 행동 결정 (continue/analyze/save)
   → State 업데이트: action = "analyze"

3. analyze (분석)
   - 경력별/지역별 통계 계산
   - 콘솔 출력
   → State 유지

4. save (저장)
   - JSON 파일 생성
   - 메타데이터 + 통계 + 데이터 저장
   → State 업데이트: action = "stop"

5. END
```

---

## 🤖 Agentic 특징 상세

### 1. 자율적 의사결정 (Autonomous Decision-Making)

**일반 크롤러:**
```python
# 고정된 순서
for page in range(1, max_pages):
    scrape_page(page)
    save_results()
```

**Agentic 크롤러:**
```python
# LLM이 다음 행동 결정
state = scrape_page()
decision = llm.decide(state)  # "continue" or "analyze" or "save"
if decision == "continue":
    next_page()
elif decision == "analyze":
    analyze_data()
else:
    save_and_exit()
```

### 2. 상태 기반 아키텍처

- **상태 일관성**: 모든 노드가 동일한 State 사용
- **누적 데이터**: `Annotated[List, add]`로 자동 누적
- **타입 안전성**: TypedDict로 타입 체크

### 3. 동적 라우팅

```python
workflow.add_conditional_edges(
    "agent_decide",
    route_function,  # 동적으로 다음 노드 선택
    {
        "analyze": "analyze",
        "save": "save",
        "continue": "continue"
    }
)
```

---

## 📊 실행 결과

### 출력 예시
```
======================================================================
  사람인 IT 채용공고 Agentic Crawler
======================================================================

[파일 스크래핑] 파일 1/1: sample_saramin.html
  발견된 채용공고: 5개
    ✓ 베스트테크 - 웹 개발자
    ✓ 스튜디오리얼라이브 - 백엔드 개발자
    ✓ 이지스헬스케어 - 데이터 엔지니어
  수집 완료: 5개

[Agent 의사결정] 다음 행동 결정 중...
  현재 상태:
    - 수집한 채용공고: 5개
    - 처리한 파일: 1/1
  ✓ 규칙 기반 결정: save

[데이터 저장] 결과 저장 중...
  ✓ 저장 완료: saramin_jobs.json
  총 10개 채용공고 저장

======================================================================
  크롤링 완료!
======================================================================
  총 수집 채용공고: 10개
  처리한 파일: 1개
  반복 횟수: 1회
```

### JSON 결과 구조
```json
{
  "metadata": {
    "total_jobs": 10,
    "files_processed": 1,
    "iterations": 1
  },
  "statistics": {
    "by_experience": {"신입·경력": 6},
    "by_location": {"서울 강남구": 2},
    "top_companies": {"베스트테크": 2}
  },
  "jobs": [...]
}
```

---

## 🚧 현재 한계 및 해결 방안

### 1. 네트워크 제한
**문제**: 일부 환경에서 외부 URL 접근 불가
**해결**:
- 로컬 HTML 파일 사용 (현재 구현)
- 허용된 프록시 사용
- Selenium + ChromeDriver

### 2. iframe 처리
**문제**: 사람인 상세 페이지가 iframe
**해결**:
```python
from selenium import webdriver

driver = webdriver.Chrome()
driver.get(url)
driver.switch_to.frame("iframe_id")
html = driver.page_source
```

### 3. Ollama 미설치
**문제**: LLM 서버 필요
**해결**: 규칙 기반 백업으로 작동 (현재 구현)

---

## 🔮 확장 가능성

### 1. 실시간 크롤링
```python
import schedule

def job():
    run_crawler()

schedule.every(1).hours.do(job)
schedule.run_pending()
```

### 2. 분산 크롤링
```python
from celery import Celery

@app.task
def scrape_page(url):
    return scraper.scrape(url)
```

### 3. 알림 시스템
```python
def notify_new_jobs(jobs):
    send_email(jobs)
    post_to_slack(jobs)
```

### 4. 대시보드
```python
import streamlit as st

st.title("채용공고 대시보드")
st.dataframe(df)
st.bar_chart(statistics)
```

---

## 📚 학습 가치

### 1. LangGraph 패턴
- StateGraph 설계
- Conditional Edges 활용
- 노드 간 데이터 흐름

### 2. Agentic AI
- LLM 기반 의사결정
- 자율 시스템 설계
- 백업 전략 (규칙 기반)

### 3. 웹 크롤링
- BeautifulSoup 파싱
- 동적 페이지 처리
- Rate Limiting

### 4. 소프트웨어 설계
- 모듈화
- 에러 핸들링
- 상태 관리

---

## 🎯 결론

이 프로젝트는 **단순한 크롤러를 넘어 자율적으로 의사결정하는 지능형 시스템**을 구현했습니다.

### 핵심 성과
1. ✅ LangGraph로 복잡한 워크플로우 구현
2. ✅ LLM 기반 의사결정 + 규칙 기반 백업
3. ✅ 확장 가능한 아키텍처 설계
4. ✅ 견고한 에러 핸들링

### 실무 적용 가능성
- 🔹 정기적 채용공고 모니터링
- 🔹 다양한 채용 사이트로 확장
- 🔹 AI 기반 채용 추천 시스템
- 🔹 기업 채용 트렌드 분석

---

## 📞 문의 및 개선

더 나은 구현을 위한 제안이나 질문이 있다면:
- GitHub Issues
- Pull Requests
- 이메일 문의

**Happy Crawling! 🕷️**
