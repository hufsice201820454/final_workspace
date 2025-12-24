"""
사람인 IT 채용공고 Agentic Crawler (로컬 HTML 데모 버전)
LangGraph + AutoScraper + Ollama를 사용한 자율적 크롤링 시스템
"""

import json
import time
from typing import TypedDict, List, Dict, Annotated
from operator import add
from bs4 import BeautifulSoup
from langgraph.graph import StateGraph, END

# ===== State 정의 =====
class CrawlerState(TypedDict):
    """크롤러의 상태를 관리하는 State"""
    html_files: List[str]  # 크롤링할 HTML 파일 리스트
    current_file_idx: int  # 현재 처리 중인 파일 인덱스
    job_listings: Annotated[List[Dict], add]  # 수집한 채용공고 리스트
    detail_urls: List[str]  # 상세 페이지 URL 리스트
    action: str  # 다음 행동 (continue, scrape_detail, save, stop)
    error_log: Annotated[List[str], add]  # 에러 로그
    iteration: int  # 현재 반복 횟수


# ===== 노드 함수들 =====

def scrape_html_file(state: CrawlerState) -> CrawlerState:
    """로컬 HTML 파일에서 채용공고 리스트 스크래핑"""
    current_idx = state['current_file_idx']
    
    if current_idx >= len(state['html_files']):
        print("\n[파일 스크래핑] 모든 파일 처리 완료")
        return {
            **state,
            "action": "save"
        }
    
    html_file = state['html_files'][current_idx]
    print(f"\n[파일 스크래핑] 파일 {current_idx + 1}/{len(state['html_files'])}: {html_file}")
    
    try:
        # HTML 파일 읽기
        with open(html_file, 'r', encoding='utf-8') as f:
            html_content = f.read()
        
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # 채용공고 항목 파싱
        job_items = soup.find_all('div', class_='item_recruit')
        
        job_listings = []
        detail_urls = []
        
        print(f"  발견된 채용공고: {len(job_items)}개")
        
        for item in job_items:
            try:
                # 회사명
                company_elem = item.find('strong', class_='corp_name')
                company_name = company_elem.get_text(strip=True) if company_elem else "N/A"
                
                # 채용 제목
                title_elem = item.find('a', class_='str_tit')
                job_title = title_elem.get_text(strip=True) if title_elem else "N/A"
                
                # 상세 페이지 링크
                if title_elem and 'href' in title_elem.attrs:
                    detail_url = "https://www.saramin.co.kr" + title_elem['href']
                    detail_urls.append(detail_url)
                else:
                    detail_url = "N/A"
                
                # 마감일
                deadline_elem = item.find('span', class_='date')
                deadline = deadline_elem.get_text(strip=True) if deadline_elem else "N/A"
                
                # 경력 조건
                career_elem = item.find('span', class_='career')
                experience = career_elem.get_text(strip=True) if career_elem else "N/A"
                
                # 지역
                location_elem = item.find('span', class_='work_place')
                location = location_elem.get_text(strip=True) if location_elem else "N/A"
                
                job_data = {
                    "company": company_name,
                    "title": job_title,
                    "deadline": deadline,
                    "experience": experience,
                    "location": location,
                    "detail_url": detail_url,
                    "skills": ["Python", "React", "Node.js", "Docker"],  # 샘플 스킬
                    "job_category": ["백엔드 개발", "웹 개발"]  # 샘플 직군
                }
                
                job_listings.append(job_data)
                print(f"    ✓ {company_name} - {job_title}")
                
            except Exception as e:
                state['error_log'].append(f"항목 파싱 에러: {str(e)}")
                continue
        
        print(f"  수집 완료: {len(job_listings)}개")
        
        return {
            **state,
            "job_listings": job_listings,
            "detail_urls": detail_urls,
            "current_file_idx": current_idx + 1
        }
        
    except Exception as e:
        error_msg = f"파일 스크래핑 에러: {str(e)}"
        print(f"  ✗ {error_msg}")
        return {
            **state,
            "error_log": [error_msg],
            "action": "stop"
        }


def agent_decide(state: CrawlerState) -> CrawlerState:
    """Agent가 다음 행동을 결정 (규칙 기반 또는 LLM)"""
    print("\n[Agent 의사결정] 다음 행동 결정 중...")
    
    total_jobs = len(state['job_listings'])
    current_idx = state['current_file_idx']
    total_files = len(state['html_files'])
    
    print(f"  현재 상태:")
    print(f"    - 수집한 채용공고: {total_jobs}개")
    print(f"    - 처리한 파일: {current_idx}/{total_files}")
    print(f"    - 반복 횟수: {state['iteration']}")
    
    # Ollama LLM 사용 시도
    try:
        from langchain_ollama import ChatOllama
        from langchain_core.messages import HumanMessage, SystemMessage
        
        llm = ChatOllama(
            model="llama3.2",
            temperature=0.1,
            base_url="http://localhost:11434"  # Ollama 기본 포트
        )
        
        system_msg = SystemMessage(content="""
당신은 웹 크롤링 전문 AI 에이전트입니다.
현재 사람인에서 IT 채용공고를 수집하고 있습니다.

다음 중 하나를 선택해주세요:
- continue: 다음 파일 계속 처리
- analyze: 수집한 데이터 분석
- save: 데이터 저장 후 종료

JSON 형식으로 응답: {"action": "continue", "reason": "이유"}
""")
        
        user_msg = HumanMessage(content=f"""
현재 상태:
- 수집한 채용공고: {total_jobs}개
- 처리한 파일: {current_idx}/{total_files}
- 에러 수: {len(state['error_log'])}개

다음 행동을 추천해주세요.
""")
        
        response = llm.invoke([system_msg, user_msg])
        
        # LLM 응답 파싱
        try:
            import re
            json_match = re.search(r'\{[^}]+\}', response.content)
            if json_match:
                decision = json.loads(json_match.group())
                action = decision.get('action', 'continue')
                reason = decision.get('reason', '알 수 없음')
                print(f"  ✓ LLM 결정: {action}")
                print(f"    이유: {reason}")
            else:
                raise ValueError("JSON 형식 없음")
        except Exception as parse_err:
            print(f"  ! LLM 응답 파싱 실패, 규칙 기반 사용")
            action = None
            
    except Exception as e:
        print(f"  ! LLM 사용 불가 ({type(e).__name__}), 규칙 기반 결정")
        action = None
    
    # 규칙 기반 결정 (LLM 실패 시 또는 백업)
    if action is None:
        if current_idx >= total_files:
            action = 'save'
            print(f"  ✓ 규칙 기반 결정: save (모든 파일 처리 완료)")
        elif total_jobs > 0:
            action = 'analyze'
            print(f"  ✓ 규칙 기반 결정: analyze (데이터 분석)")
        else:
            action = 'continue'
            print(f"  ✓ 규칙 기반 결정: continue (계속 수집)")
    
    return {
        **state,
        "action": action,
        "iteration": state['iteration'] + 1
    }


def analyze_data(state: CrawlerState) -> CrawlerState:
    """수집한 데이터 분석"""
    print("\n[데이터 분석] 채용공고 분석 중...")
    
    jobs = state['job_listings']
    
    if not jobs:
        print("  분석할 데이터 없음")
        return state
    
    # 통계 분석
    total_count = len(jobs)
    
    # 경력별 분류
    experience_stats = {}
    for job in jobs:
        exp = job.get('experience', 'N/A')
        experience_stats[exp] = experience_stats.get(exp, 0) + 1
    
    # 지역별 분류
    location_stats = {}
    for job in jobs:
        loc = job.get('location', 'N/A')
        location_stats[loc] = location_stats.get(loc, 0) + 1
    
    print(f"  총 채용공고: {total_count}개")
    print(f"\n  경력별 분포:")
    for exp, count in sorted(experience_stats.items(), key=lambda x: x[1], reverse=True):
        print(f"    - {exp}: {count}개")
    
    print(f"\n  지역별 분포:")
    for loc, count in sorted(location_stats.items(), key=lambda x: x[1], reverse=True)[:5]:
        print(f"    - {loc}: {count}개")
    
    return state


def save_results(state: CrawlerState) -> CrawlerState:
    """수집한 데이터를 JSON 파일로 저장"""
    print("\n[데이터 저장] 결과 저장 중...")
    
    output_file = "/mnt/user-data/outputs/saramin_jobs.json"
    
    try:
        # 통계 생성
        jobs = state['job_listings']
        
        experience_stats = {}
        location_stats = {}
        company_stats = {}
        
        for job in jobs:
            exp = job.get('experience', 'N/A')
            loc = job.get('location', 'N/A')
            company = job.get('company', 'N/A')
            
            experience_stats[exp] = experience_stats.get(exp, 0) + 1
            location_stats[loc] = location_stats.get(loc, 0) + 1
            company_stats[company] = company_stats.get(company, 0) + 1
        
        output_data = {
            "metadata": {
                "total_jobs": len(jobs),
                "files_processed": state['current_file_idx'],
                "iterations": state['iteration'],
                "errors_count": len(state['error_log'])
            },
            "statistics": {
                "by_experience": experience_stats,
                "by_location": location_stats,
                "top_companies": dict(sorted(company_stats.items(), key=lambda x: x[1], reverse=True)[:10])
            },
            "jobs": jobs,
            "errors": state['error_log']
        }
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, ensure_ascii=False, indent=2)
        
        print(f"  ✓ 저장 완료: {output_file}")
        print(f"  총 {len(jobs)}개 채용공고 저장")
        
    except Exception as e:
        print(f"  ✗ 저장 실패: {str(e)}")
        state['error_log'].append(f"저장 실패: {str(e)}")
    
    return {
        **state,
        "action": "stop"
    }


# ===== 라우팅 함수 =====

def route_after_scrape(state: CrawlerState) -> str:
    """스크래핑 후 다음 노드 결정"""
    if state.get('action') == 'stop' or state.get('action') == 'save':
        return "save"
    return "agent_decide"


def route_after_agent_decision(state: CrawlerState) -> str:
    """Agent 결정 후 다음 노드 선택"""
    action = state.get('action', 'continue')
    
    if action == 'analyze':
        return "analyze"
    elif action == 'save' or action == 'stop':
        return "save"
    else:  # continue
        return "continue"


def route_after_analyze(state: CrawlerState) -> str:
    """분석 후 다음 노드 결정"""
    if state['current_file_idx'] >= len(state['html_files']):
        return "save"
    return "continue"


def route_after_continue(state: CrawlerState) -> str:
    """계속 진행 시 다음 노드 결정"""
    if state['current_file_idx'] >= len(state['html_files']):
        return "save"
    return "scrape"


# ===== LangGraph 구성 =====

def create_crawler_graph():
    """크롤러 그래프 생성"""
    
    # StateGraph 초기화
    workflow = StateGraph(CrawlerState)
    
    # 노드 추가
    workflow.add_node("scrape", scrape_html_file)
    workflow.add_node("agent_decide", agent_decide)
    workflow.add_node("analyze", analyze_data)
    workflow.add_node("continue", lambda state: {**state})  # pass-through
    workflow.add_node("save", save_results)
    
    # 엣지 추가 (라우팅)
    workflow.add_conditional_edges(
        "scrape",
        route_after_scrape,
        {
            "agent_decide": "agent_decide",
            "save": "save"
        }
    )
    
    workflow.add_conditional_edges(
        "agent_decide",
        route_after_agent_decision,
        {
            "analyze": "analyze",
            "save": "save",
            "continue": "continue"
        }
    )
    
    workflow.add_conditional_edges(
        "analyze",
        route_after_analyze,
        {
            "continue": "continue",
            "save": "save"
        }
    )
    
    workflow.add_conditional_edges(
        "continue",
        route_after_continue,
        {
            "scrape": "scrape",
            "save": "save"
        }
    )
    
    workflow.add_edge("save", END)
    
    # 시작 노드 설정
    workflow.set_entry_point("scrape")
    
    return workflow.compile()


# ===== 메인 실행 =====

def main():
    """메인 함수"""
    print("="*70)
    print("  사람인 IT 채용공고 Agentic Crawler")
    print("  LangGraph + AutoScraper + Ollama (Optional)")
    print("="*70)
    
    # 초기 상태 설정
    initial_state = {
        "html_files": ["/home/claude/sample_saramin.html"],  # 로컬 HTML 파일
        "current_file_idx": 0,
        "job_listings": [],
        "detail_urls": [],
        "action": "continue",
        "error_log": [],
        "iteration": 0
    }
    
    # 그래프 생성 및 실행
    app = create_crawler_graph()
    
    print("\n[그래프 구조]")
    print("  scrape → agent_decide → analyze/continue → save")
    print()
    
    try:
        # 그래프 실행
        final_state = app.invoke(initial_state)
        
        print("\n" + "="*70)
        print("  크롤링 완료!")
        print("="*70)
        print(f"  총 수집 채용공고: {len(final_state['job_listings'])}개")
        print(f"  처리한 파일: {final_state['current_file_idx']}개")
        print(f"  반복 횟수: {final_state['iteration']}회")
        print(f"  발생한 에러: {len(final_state['error_log'])}개")
        
        if final_state['job_listings']:
            print(f"\n  샘플 채용공고:")
            for job in final_state['job_listings'][:3]:
                print(f"    - {job['company']}: {job['title']}")
                print(f"      위치: {job['location']}, 경력: {job['experience']}, 마감: {job['deadline']}")
        
        if final_state['error_log']:
            print("\n  에러 로그:")
            for err in final_state['error_log'][:3]:
                print(f"    - {err}")
        
        print("\n  결과 파일: /mnt/user-data/outputs/saramin_jobs.json")
        
    except Exception as e:
        print(f"\n✗ 크롤링 실패: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
