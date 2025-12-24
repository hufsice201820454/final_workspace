# Define your item pipelines here
#
# Don't forget to add your pipeline to the ITEM_PIPELINES setting
# See: https://docs.scrapy.org/en/latest/topics/item-pipeline.html

import json
import csv
import os
from datetime import datetime
from pathlib import Path


class DataCleaningPipeline:
    """
    데이터 정제 파이프라인
    """
    
    def process_item(self, item, spider):
        """
        아이템 데이터 정제 및 검증
        """
        # 필수 필드 검증
        required_fields = ['company_name', 'posting_date', 'experience_level', 
                          'skills', 'job_category']
        
        for field in required_fields:
            if field not in item or not item[field]:
                spider.logger.warning(f"Missing required field: {field} in {item.get('url', 'unknown')}")
        
        # 스킬이 리스트가 아니면 변환
        if 'skills' in item and not isinstance(item['skills'], list):
            if item['skills']:
                item['skills'] = [item['skills']]
            else:
                item['skills'] = []
        
        # 빈 문자열을 None으로 변환
        for key, value in item.items():
            if isinstance(value, str) and value.strip() == '':
                item[key] = None
        
        return item


class JsonExportPipeline:
    """
    JSON 파일로 내보내기 파이프라인
    """
    
    def open_spider(self, spider):
        """Spider 시작 시 호출"""
        # 출력 디렉토리 생성
        output_dir = Path('output')
        output_dir.mkdir(exist_ok=True)
        
        # JSON 파일 생성
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'saramin_it_jobs_{timestamp}.json'
        self.file = open(output_dir / filename, 'w', encoding='utf-8')
        self.file.write('[\n')
        self.first_item = True
        
        spider.logger.info(f"JSON output file created: {filename}")
    
    def close_spider(self, spider):
        """Spider 종료 시 호출"""
        self.file.write('\n]')
        self.file.close()
        spider.logger.info(f"JSON export completed")
    
    def process_item(self, item, spider):
        """아이템을 JSON으로 저장"""
        if not self.first_item:
            self.file.write(',\n')
        else:
            self.first_item = False
        
        # 스킬 리스트를 JSON 배열로 변환
        item_dict = dict(item)
        
        line = json.dumps(item_dict, ensure_ascii=False, indent=2)
        self.file.write(line)
        
        return item


class CsvExportPipeline:
    """
    CSV 파일로 내보내기 파이프라인
    """
    
    def open_spider(self, spider):
        """Spider 시작 시 호출"""
        # 출력 디렉토리 생성
        output_dir = Path('output')
        output_dir.mkdir(exist_ok=True)
        
        # CSV 파일 생성
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'saramin_it_jobs_{timestamp}.csv'
        self.file = open(output_dir / filename, 'w', newline='', encoding='utf-8-sig')
        
        # CSV Writer 생성
        self.fieldnames = [
            'company_name', 'posting_date', 'experience_level', 'skills', 
            'job_category', 'job_title', 'location', 'salary', 'job_type',
            'education', 'deadline', 'url', 'crawled_date'
        ]
        
        self.writer = csv.DictWriter(self.file, fieldnames=self.fieldnames, 
                                     extrasaction='ignore')
        self.writer.writeheader()
        
        spider.logger.info(f"CSV output file created: {filename}")
    
    def close_spider(self, spider):
        """Spider 종료 시 호출"""
        self.file.close()
        spider.logger.info(f"CSV export completed")
    
    def process_item(self, item, spider):
        """아이템을 CSV로 저장"""
        # 스킬 리스트를 문자열로 변환
        item_dict = dict(item)
        if 'skills' in item_dict and isinstance(item_dict['skills'], list):
            item_dict['skills'] = ', '.join(item_dict['skills'])
        
        # CSV에 쓰기
        self.writer.writerow(item_dict)
        
        return item


class StatisticsPipeline:
    """
    크롤링 통계 파이프라인
    """
    
    def open_spider(self, spider):
        """Spider 시작 시 호출"""
        self.item_count = 0
        self.companies = set()
        self.skills_counter = {}
        self.categories = {}
    
    def close_spider(self, spider):
        """Spider 종료 시 호출 - 통계 출력"""
        spider.logger.info("\n" + "="*60)
        spider.logger.info("크롤링 통계")
        spider.logger.info("="*60)
        spider.logger.info(f"총 채용공고 수: {self.item_count}")
        spider.logger.info(f"총 기업 수: {len(self.companies)}")
        
        # 상위 10개 스킬
        if self.skills_counter:
            spider.logger.info("\n상위 10개 기술 스택:")
            top_skills = sorted(self.skills_counter.items(), 
                              key=lambda x: x[1], reverse=True)[:10]
            for skill, count in top_skills:
                spider.logger.info(f"  - {skill}: {count}건")
        
        # 직군별 통계
        if self.categories:
            spider.logger.info("\n직군별 채용공고 수:")
            for category, count in sorted(self.categories.items(), 
                                         key=lambda x: x[1], reverse=True):
                spider.logger.info(f"  - {category}: {count}건")
        
        spider.logger.info("="*60)
    
    def process_item(self, item, spider):
        """통계 수집"""
        self.item_count += 1
        
        # 기업 수집
        if item.get('company_name'):
            self.companies.add(item['company_name'])
        
        # 스킬 통계
        if item.get('skills'):
            for skill in item['skills']:
                if skill:
                    self.skills_counter[skill] = self.skills_counter.get(skill, 0) + 1
        
        # 직군 통계
        if item.get('job_category'):
            category = item['job_category']
            self.categories[category] = self.categories.get(category, 0) + 1
        
        return item
