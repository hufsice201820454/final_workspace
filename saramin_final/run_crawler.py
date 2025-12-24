#!/usr/bin/env python3
"""
사람인 IT 채용공고 크롤러 실행 스크립트

사용법:
    python run_crawler.py                    # 기본 실행
    python run_crawler.py --pages 50         # 최대 50페이지 크롤링
    python run_crawler.py --output mydata    # 출력 디렉토리 지정
"""

import sys
import os
from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings

# 프로젝트 루트 디렉토리를 Python 경로에 추가
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from saramin_crawler.spiders.saramin_it_spider import SaraminITSpider


def run_crawler(max_pages=100, output_dir='output'):
    """
    크롤러 실행
    
    Args:
        max_pages: 크롤링할 최대 페이지 수
        output_dir: 결과 파일을 저장할 디렉토리
    """
    # Scrapy 설정 로드
    settings = get_project_settings()
    
    # 출력 디렉토리 설정
    if output_dir:
        settings.set('OUTPUT_DIR', output_dir)
    
    # 크롤러 프로세스 생성
    process = CrawlerProcess(settings)
    
    # Spider 실행
    process.crawl(SaraminITSpider, max_pages=max_pages)
    
    print("\n" + "="*70)
    print("사람인 IT 채용공고 크롤러 시작")
    print("="*70)
    print(f"최대 크롤링 페이지: {max_pages}")
    print(f"출력 디렉토리: {output_dir}")
    print("="*70 + "\n")
    
    # 크롤링 시작
    process.start()
    
    print("\n" + "="*70)
    print("크롤링 완료!")
    print(f"결과 파일은 '{output_dir}' 디렉토리에서 확인하세요.")
    print("="*70 + "\n")


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(
        description='사람인 IT 채용공고 크롤러'
    )
    parser.add_argument(
        '--pages',
        type=int,
        default=100,
        help='크롤링할 최대 페이지 수 (기본값: 100)'
    )
    parser.add_argument(
        '--output',
        type=str,
        default='output',
        help='결과 파일을 저장할 디렉토리 (기본값: output)'
    )
    
    args = parser.parse_args()
    
    run_crawler(max_pages=args.pages, output_dir=args.output)
