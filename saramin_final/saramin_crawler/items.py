# Define here the models for your scraped items
#
# See documentation in:
# https://docs.scrapy.org/en/latest/topics/items.html

import scrapy


class JobPostingItem(scrapy.Item):
    """사람인 IT 채용공고 아이템"""
    
    # 필수 필드
    company_name = scrapy.Field()          # 기업명
    posting_date = scrapy.Field()          # 등록일/마감일
    experience_level = scrapy.Field()      # 경력/신입 (예: 신입, 경력, 경력무관)
    skills = scrapy.Field()                # 기술 스택 (리스트)
    job_category = scrapy.Field()          # 상세 직군 (예: 백엔드, 프론트엔드)
    
    # 추가 유용한 필드
    job_title = scrapy.Field()             # 채용 공고 제목
    location = scrapy.Field()              # 근무지
    salary = scrapy.Field()                # 급여
    job_type = scrapy.Field()              # 고용형태 (정규직, 계약직 등)
    education = scrapy.Field()             # 학력
    deadline = scrapy.Field()              # 마감일
    url = scrapy.Field()                   # 공고 URL
    company_url = scrapy.Field()           # 기업 URL
    crawled_date = scrapy.Field()          # 크롤링 날짜
    
    # 상세 정보
    job_description = scrapy.Field()       # 직무 내용
    requirements = scrapy.Field()          # 자격 요건
    preferred = scrapy.Field()             # 우대사항
    benefits = scrapy.Field()              # 복리후생
