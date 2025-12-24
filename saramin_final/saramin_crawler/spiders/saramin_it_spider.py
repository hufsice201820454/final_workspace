"""
사람인 IT 채용공고 크롤러

사람인(saramin.co.kr)에서 IT 관련 채용공고를 크롤링합니다.
"""

import scrapy
from scrapy.http import Response
from datetime import datetime
import re
from saramin_crawler.items import JobPostingItem


class SaraminITSpider(scrapy.Spider):
    name = 'saramin_it'
    allowed_domains = ['saramin.co.kr']
    
    # 사람인 IT 채용공고 검색 URL
    # 카테고리: IT·인터넷 (cat_kewd=84)
    start_urls = [
        'https://www.saramin.co.kr/zf_user/search/recruit?searchType=search&searchword=IT&cat_kewd=84'
    ]
    
    custom_settings = {
        'DOWNLOAD_DELAY': 1,  # 요청 간 지연 시간
        'CONCURRENT_REQUESTS_PER_DOMAIN': 1,  # 동시 요청 수 제한
    }
    
    def parse(self, response: Response):
        """
        채용공고 목록 페이지 파싱
        """
        self.logger.info(f"Parsing page: {response.url}")
        
        # 채용공고 목록 추출
        # 사람인의 실제 셀렉터는 사이트 구조에 따라 조정 필요
        job_items = response.css('.item_recruit')
        
        if not job_items:
            # 대체 셀렉터 시도
            job_items = response.css('.list_item')
        
        self.logger.info(f"Found {len(job_items)} job postings")
        
        for item in job_items:
            # 상세 페이지 URL 추출
            detail_url = item.css('.job_tit a::attr(href)').get()
            
            if not detail_url:
                detail_url = item.css('a.str_tit::attr(href)').get()
            
            if detail_url:
                # 상대 URL을 절대 URL로 변환
                detail_url = response.urljoin(detail_url)
                
                # 목록에서 기본 정보 추출 (상세 페이지에서 더 많은 정보 수집)
                yield scrapy.Request(
                    detail_url,
                    callback=self.parse_detail,
                    meta={'url': detail_url}
                )
        
        # 다음 페이지 처리 (페이지네이션)
        next_page = response.css('.pagination a.next::attr(href)').get()
        
        if not next_page:
            # 대체 셀렉터
            next_page = response.css('.btn_pgnext::attr(href)').get()
        
        if not next_page:
            # 페이지 번호로 찾기
            current_page = response.meta.get('page', 1)
            max_pages = response.meta.get('max_pages', 100)  # 최대 100페이지
            
            if current_page < max_pages:
                next_page_num = current_page + 1
                # URL 파라미터에 페이지 추가
                base_url = response.url.split('&recruitPage=')[0].split('?')[0]
                params = response.url.split('?')[1] if '?' in response.url else ''
                next_page = f"{base_url}?{params}&recruitPage={next_page_num}"
                
                yield scrapy.Request(
                    next_page,
                    callback=self.parse,
                    meta={'page': next_page_num, 'max_pages': max_pages}
                )
        elif next_page:
            next_page = response.urljoin(next_page)
            yield scrapy.Request(next_page, callback=self.parse)
    
    def parse_detail(self, response: Response):
        """
        채용공고 상세 페이지 파싱
        """
        item = JobPostingItem()
        
        # 크롤링 날짜
        item['crawled_date'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        item['url'] = response.meta.get('url', response.url)
        
        # 1. 기업명 추출
        item['company_name'] = self.extract_company_name(response)
        
        # 2. 날짜 추출 (등록일/마감일)
        item['posting_date'] = self.extract_posting_date(response)
        item['deadline'] = self.extract_deadline(response)
        
        # 3. 경력/신입 유무 추출
        item['experience_level'] = self.extract_experience_level(response)
        
        # 4. 스킬 추출
        item['skills'] = self.extract_skills(response)
        
        # 5. 상세 직군 추출
        item['job_category'] = self.extract_job_category(response)
        
        # 추가 정보
        item['job_title'] = self.extract_job_title(response)
        item['location'] = self.extract_location(response)
        item['salary'] = self.extract_salary(response)
        item['job_type'] = self.extract_job_type(response)
        item['education'] = self.extract_education(response)
        item['job_description'] = self.extract_job_description(response)
        item['requirements'] = self.extract_requirements(response)
        item['preferred'] = self.extract_preferred(response)
        item['benefits'] = self.extract_benefits(response)
        
        self.logger.info(f"Scraped: {item['company_name']} - {item['job_title']}")
        
        yield item
    
    def extract_company_name(self, response: Response) -> str:
        """기업명 추출"""
        company = response.css('.company_nm a::text').get()
        if not company:
            company = response.css('.company .company_name::text').get()
        if not company:
            company = response.css('.tit_company::text').get()
        return company.strip() if company else ''
    
    def extract_posting_date(self, response: Response) -> str:
        """등록일 추출"""
        date = response.css('.info_period .date::text').get()
        if not date:
            date = response.css('.recruit_info .date::text').get()
        if not date:
            # 텍스트에서 날짜 패턴 찾기
            text = response.css('.info_period::text').getall()
            for t in text:
                match = re.search(r'\d{4}\.\d{2}\.\d{2}', t)
                if match:
                    date = match.group()
                    break
        return date.strip() if date else ''
    
    def extract_deadline(self, response: Response) -> str:
        """마감일 추출"""
        deadline = response.css('.info_period .date:last-child::text').get()
        if not deadline:
            deadline = response.css('.deadline::text').get()
        if not deadline:
            # "~ YYYY.MM.DD" 형식
            text = ' '.join(response.css('.info_period::text').getall())
            match = re.search(r'~\s*(\d{4}\.\d{2}\.\d{2})', text)
            if match:
                deadline = match.group(1)
        return deadline.strip() if deadline else ''
    
    def extract_experience_level(self, response: Response) -> str:
        """경력/신입 정보 추출"""
        # 방법 1: 경력 조건 섹션에서 추출
        experience = response.css('.recruit_condition .career::text').get()
        
        if not experience:
            # 방법 2: 조건 항목에서 추출
            conditions = response.css('.recruit_condition dl')
            for condition in conditions:
                dt = condition.css('dt::text').get()
                if dt and '경력' in dt:
                    experience = condition.css('dd::text').get()
                    break
        
        if not experience:
            # 방법 3: 전체 텍스트에서 패턴 찾기
            text = response.css('.recruit_condition::text').getall()
            text = ' '.join(text)
            if '신입' in text:
                experience = '신입'
            elif '경력무관' in text or '무관' in text:
                experience = '경력무관'
            elif re.search(r'\d+년', text):
                experience = re.search(r'경력\s*\d+년[^가-힣]*', text)
                experience = experience.group() if experience else '경력'
            else:
                experience = '정보없음'
        
        return experience.strip() if experience else '정보없음'
    
    def extract_skills(self, response: Response) -> list:
        """기술 스택 추출"""
        skills = []
        
        # 방법 1: 기술 태그에서 추출
        skill_items = response.css('.recruit_info_detail .skills .skill::text').getall()
        skills.extend(skill_items)
        
        # 방법 2: 직무 키워드에서 추출
        if not skills:
            skill_items = response.css('.jv_keyword span::text').getall()
            skills.extend(skill_items)
        
        # 방법 3: 상세 설명에서 추출
        if not skills:
            description = response.css('.user_content').get()
            if description:
                # 일반적인 IT 기술 스택 키워드
                tech_keywords = [
                    'Python', 'Java', 'JavaScript', 'TypeScript', 'C\\+\\+', 'C#',
                    'React', 'Vue', 'Angular', 'Node.js', 'Spring', 'Django',
                    'AWS', 'Azure', 'GCP', 'Docker', 'Kubernetes',
                    'MySQL', 'PostgreSQL', 'MongoDB', 'Redis',
                    'Git', 'Jenkins', 'Jira', 'Slack'
                ]
                
                for keyword in tech_keywords:
                    if re.search(keyword, description, re.IGNORECASE):
                        skills.append(keyword)
        
        # 중복 제거 및 정리
        skills = list(set([s.strip() for s in skills if s.strip()]))
        
        return skills
    
    def extract_job_category(self, response: Response) -> str:
        """상세 직군 추출"""
        # 방법 1: 직무 분야에서 추출
        category = response.css('.recruit_condition .job_sector::text').get()
        
        if not category:
            # 방법 2: 직무 조건에서 추출
            conditions = response.css('.recruit_condition dl')
            for condition in conditions:
                dt = condition.css('dt::text').get()
                if dt and ('직무' in dt or '직종' in dt):
                    category = condition.css('dd::text').get()
                    break
        
        if not category:
            # 방법 3: 제목이나 설명에서 추출
            title = response.css('.tit_job::text').get()
            if title:
                # 일반적인 직군 키워드
                if any(word in title for word in ['백엔드', 'Backend', 'Back-end']):
                    category = '백엔드 개발'
                elif any(word in title for word in ['프론트엔드', 'Frontend', 'Front-end']):
                    category = '프론트엔드 개발'
                elif any(word in title for word in ['풀스택', 'Fullstack', 'Full-stack']):
                    category = '풀스택 개발'
                elif any(word in title for word in ['DevOps', '데브옵스']):
                    category = 'DevOps'
                elif any(word in title for word in ['데이터', 'Data']):
                    category = '데이터 엔지니어'
                elif any(word in title for word in ['AI', '인공지능', '머신러닝']):
                    category = 'AI/ML'
                elif any(word in title for word in ['앱', 'App', 'Android', 'iOS']):
                    category = '앱 개발'
                else:
                    category = 'IT 개발'
        
        return category.strip() if category else 'IT 개발'
    
    def extract_job_title(self, response: Response) -> str:
        """채용 공고 제목 추출"""
        title = response.css('.tit_job::text').get()
        if not title:
            title = response.css('h1.tit::text').get()
        if not title:
            title = response.css('.job_tit::text').get()
        return title.strip() if title else ''
    
    def extract_location(self, response: Response) -> str:
        """근무지 추출"""
        location = response.css('.recruit_condition .work_place::text').get()
        if not location:
            conditions = response.css('.recruit_condition dl')
            for condition in conditions:
                dt = condition.css('dt::text').get()
                if dt and '근무지' in dt:
                    location = condition.css('dd::text').get()
                    break
        return location.strip() if location else ''
    
    def extract_salary(self, response: Response) -> str:
        """급여 정보 추출"""
        salary = response.css('.recruit_condition .salary::text').get()
        if not salary:
            conditions = response.css('.recruit_condition dl')
            for condition in conditions:
                dt = condition.css('dt::text').get()
                if dt and '급여' in dt:
                    salary = condition.css('dd::text').get()
                    break
        return salary.strip() if salary else ''
    
    def extract_job_type(self, response: Response) -> str:
        """고용 형태 추출"""
        job_type = response.css('.recruit_condition .emp_type::text').get()
        if not job_type:
            conditions = response.css('.recruit_condition dl')
            for condition in conditions:
                dt = condition.css('dt::text').get()
                if dt and '고용' in dt:
                    job_type = condition.css('dd::text').get()
                    break
        return job_type.strip() if job_type else ''
    
    def extract_education(self, response: Response) -> str:
        """학력 조건 추출"""
        education = response.css('.recruit_condition .education::text').get()
        if not education:
            conditions = response.css('.recruit_condition dl')
            for condition in conditions:
                dt = condition.css('dt::text').get()
                if dt and '학력' in dt:
                    education = condition.css('dd::text').get()
                    break
        return education.strip() if education else ''
    
    def extract_job_description(self, response: Response) -> str:
        """직무 내용 추출"""
        description = response.css('.user_content').get()
        if description:
            # HTML 태그 제거
            description = re.sub(r'<[^>]+>', '', description)
            description = re.sub(r'\s+', ' ', description)
        return description.strip() if description else ''
    
    def extract_requirements(self, response: Response) -> str:
        """자격 요건 추출"""
        requirements = []
        sections = response.css('.user_content h4, .user_content h3')
        
        for section in sections:
            title = section.css('::text').get()
            if title and any(word in title for word in ['자격', '요건', 'Requirements']):
                # 다음 요소들에서 내용 추출
                content = section.xpath('following-sibling::*[1]//text()').getall()
                requirements.extend(content)
                break
        
        return ' '.join([r.strip() for r in requirements if r.strip()])
    
    def extract_preferred(self, response: Response) -> str:
        """우대사항 추출"""
        preferred = []
        sections = response.css('.user_content h4, .user_content h3')
        
        for section in sections:
            title = section.css('::text').get()
            if title and any(word in title for word in ['우대', 'Preferred', 'Plus']):
                content = section.xpath('following-sibling::*[1]//text()').getall()
                preferred.extend(content)
                break
        
        return ' '.join([p.strip() for p in preferred if p.strip()])
    
    def extract_benefits(self, response: Response) -> str:
        """복리후생 추출"""
        benefits = []
        sections = response.css('.user_content h4, .user_content h3')
        
        for section in sections:
            title = section.css('::text').get()
            if title and any(word in title for word in ['복리', '혜택', 'Benefits']):
                content = section.xpath('following-sibling::*[1]//text()').getall()
                benefits.extend(content)
                break
        
        return ' '.join([b.strip() for b in benefits if b.strip()])
