# 사람인 IT 채용공고 크롤러

## ✅ 수집 항목 (필수)
1. **기업명**
2. **날짜** (등록일, 마감일)
3. **경력/신입 유무**
4. **스킬** (Python, Java 등)
5. **상세 직군** (백엔드, 프론트엔드 등)

## 🚀 사용법

### 1. 설치
```bash
pip install scrapy
# 또는
pip install -r requirements.txt
```

### 2. 실행
```bash
# 기본 실행 (100페이지)
python run_crawler.py

# 페이지 제한
python run_crawler.py --pages 20

# 출력 폴더 변경
python run_crawler.py --output my_data
```

### 3. 결과 확인
`output/` 폴더에 JSON, CSV 파일 생성됨

## 📂 프로젝트 구조
```
saramin_final/
├── run_crawler.py          # 실행 스크립트
├── requirements.txt        # 필요 패키지
├── scrapy.cfg             # Scrapy 설정
└── saramin_crawler/
    ├── items.py           # 데이터 모델
    ├── settings.py        # 크롤링 설정
    ├── pipelines.py       # 데이터 저장
    └── spiders/
        └── saramin_it_spider.py  # 메인 크롤러
```

## 📊 출력 예제
```json
{
  "company_name": "네이버",
  "posting_date": "2024.11.01",
  "experience_level": "경력 3년↑",
  "skills": ["Python", "Django", "AWS"],
  "job_category": "백엔드 개발",
  "job_title": "백엔드 개발자 채용",
  "location": "서울 강남구",
  "deadline": "2024.11.30"
}
```

## ⚙️ 커스터마이징

### 검색 조건 변경
`saramin_crawler/spiders/saramin_it_spider.py` 파일에서:
```python
start_urls = [
    'https://www.saramin.co.kr/zf_user/search/recruit?searchword=Python'
]
```

### 크롤링 속도 조절
`saramin_crawler/settings.py` 파일에서:
```python
DOWNLOAD_DELAY = 2  # 요청 간 지연 시간(초)
```

## ⚠️ 주의사항
- robots.txt 준수
- 적절한 지연 시간 유지
- 개인정보 수집 금지
- 상업적 사용 전 이용약관 확인

## 🐛 문제 해결

### 데이터가 안 나와요
사람인 웹사이트 구조가 변경되었을 수 있습니다.
1. 사람인 접속
2. F12 (개발자 도구)
3. 요소 검사로 HTML 구조 확인
4. `saramin_it_spider.py`의 CSS 셀렉터 수정

### robots.txt 오류
테스트만 목적이라면 `settings.py`에서:
```python
ROBOTSTXT_OBEY = False  # 실제 사용 시 True로!
```
