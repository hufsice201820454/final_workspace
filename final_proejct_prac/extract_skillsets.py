"""
채용 공고에서 IT Skill Set을 추출하는 스크립트

1. 기술 요건/스택이 명시된 경우: 패턴 매칭으로 추출
2. 없는 경우: 정규표현식 + IT 키워드 필터링으로 추출
"""

import json
import re
from pathlib import Path
from typing import List, Dict, Set


class SkillSetExtractor:
    """채용 공고에서 IT 스킬셋을 추출하는 클래스"""

    def __init__(self, job_description_path: str = None):
        """
        Args:
            job_description_path: job_description.json 파일 경로
        """
        # 기술 요건 관련 섹션 헤더
        self.tech_section_headers = [
            r'(?:자격요건|필수\s*요건|필수\s*자격|우대\s*사항|기술\s*스택|기술\s*요구\s*사항|주요\s*기술)',
            r'(?:Required\s+Skills?|Preferred\s+Skills?|Tech\s+Stack|Technical\s+Requirements)',
            r'(?:담당\s*업무|주요\s*업무)',
        ]

        # job_description.json에서 스킬 로드
        if job_description_path:
            self._load_skills_from_json(job_description_path)
        else:
            # 기본 경로 시도
            default_path = Path(__file__).parent / 'job_description.json'
            if default_path.exists():
                self._load_skills_from_json(str(default_path))
            else:
                # job_description.json이 없으면 빈 set으로 초기화
                self.tech_keywords = set()
                self.tech_keywords_kr = set()

    def _load_skills_from_json(self, json_path: str):
        """job_description.json 파일에서 스킬 키워드 로드"""
        with open(json_path, 'r', encoding='utf-8') as f:
            job_data = json.load(f)

        tech_keywords = set()
        tech_keywords_kr = set()

        for job in job_data:
            # 공통_skill_set에서 추출
            if '공통_skill_set' in job:
                for skill in job['공통_skill_set']:
                    if skill:
                        # 영문/숫자가 포함된 경우 영문 키워드로
                        if re.search(r'[a-zA-Z0-9]', skill):
                            tech_keywords.add(skill.strip())
                        # 순수 한글인 경우 한글 키워드로
                        elif re.search(r'[가-힣]', skill):
                            tech_keywords_kr.add(skill.strip())

            # skill_set 필드에서 기술 키워드 추출
            if 'skill_set' in job and isinstance(job['skill_set'], str):
                skill_text = job['skill_set']
                # 괄호 안의 기술들 추출 (예: "웹 프레임워크(React, Angular, Vue.js)")
                matches = re.findall(r'\(([^)]+)\)', skill_text)
                for match in matches:
                    # 쉼표로 분리
                    items = [item.strip() for item in match.split(',')]
                    for item in items:
                        if item:
                            # 영문/숫자가 포함된 경우
                            if re.search(r'[a-zA-Z0-9]', item):
                                tech_keywords.add(item)
                            # 순수 한글
                            elif re.search(r'[가-힣]', item):
                                tech_keywords_kr.add(item)

        self.tech_keywords = tech_keywords
        self.tech_keywords_kr = tech_keywords_kr

        print(f"스킬 사전 로드 완료: 영문 {len(self.tech_keywords)}개, 한글 {len(self.tech_keywords_kr)}개")

    def extract_tech_keywords(self, text: str) -> Set[str]:
        """텍스트에서 기술 키워드 추출"""
        skills = set()

        # 영문 기술 키워드 추출 (대소문자 무시, 단어 경계 고려)
        for keyword in self.tech_keywords:
            # 단어 경계 패턴 (알파벳/숫자만 단어로 간주)
            pattern = r'\b' + re.escape(keyword) + r'\b'
            if re.search(pattern, text, re.IGNORECASE):
                skills.add(keyword)

        # 한글 기술 키워드 추출
        for keyword in self.tech_keywords_kr:
            if keyword in text:
                skills.add(keyword)

        return skills

    def extract_from_sections(self, text: str) -> Set[str]:
        """기술 요건 섹션을 찾아 집중적으로 추출"""
        skills = set()

        # 섹션 헤더를 찾아서 해당 영역만 추출
        for header_pattern in self.tech_section_headers:
            # 헤더부터 다음 헤더 또는 빈 줄까지
            pattern = f'{header_pattern}[:\s]*\n(.*?)(?=\n\n|###|##|자격요건|우대사항|전형안내|근무|기타|\Z)'
            matches = re.finditer(pattern, text, re.IGNORECASE | re.DOTALL)

            for match in matches:
                section_text = match.group(1) if match.lastindex >= 1 else match.group(0)
                # 섹션에서 키워드 추출 (가중치 부여를 위해 별도 처리)
                section_skills = self.extract_tech_keywords(section_text)
                skills.update(section_skills)

        return skills

    def extract_from_bullet_points(self, text: str) -> Set[str]:
        """불릿 포인트에서 기술 키워드 추출"""
        skills = set()

        # 불릿 포인트 패턴 (•, -, *, 숫자 등)
        bullet_pattern = r'(?:^|\n)\s*(?:•|·|-|\*|\d+\.)\s*(.+?)(?=\n|$)'
        matches = re.finditer(bullet_pattern, text, re.MULTILINE)

        for match in matches:
            bullet_text = match.group(1)
            # 경험, 개발, 사용, 활용 등의 키워드가 포함된 불릿만
            if re.search(r'(?:경험|개발|사용|활용|구축|운영|설계|지식|이해|가능)', bullet_text):
                bullet_skills = self.extract_tech_keywords(bullet_text)
                skills.update(bullet_skills)

        return skills

    def extract_skillset(self, description: str) -> List[str]:
        """
        채용 공고 description에서 skill_set 추출

        Args:
            description: 채용 공고 전문

        Returns:
            추출된 skill_set 리스트
        """
        if not description or len(description.strip()) < 50:
            return []

        all_skills = set()

        # 1단계: 기술 요건 섹션에서 추출 (최우선)
        section_skills = self.extract_from_sections(description)
        all_skills.update(section_skills)

        # 2단계: 불릿 포인트에서 추출
        bullet_skills = self.extract_from_bullet_points(description)
        all_skills.update(bullet_skills)

        # 3단계: 전체 텍스트에서 추출 (보완)
        # 섹션과 불릿에서 충분히 추출되지 않은 경우만
        if len(all_skills) < 5:
            text_skills = self.extract_tech_keywords(description)
            all_skills.update(text_skills)

        # 중복 제거 및 정렬 (대소문자 정규화)
        unique_skills = {}
        for skill in all_skills:
            skill_lower = skill.lower()
            if skill_lower not in unique_skills:
                unique_skills[skill_lower] = skill

        return sorted(unique_skills.values(), key=lambda x: x.lower())

    def process_json_file(self, input_path: Path, output_path: Path) -> Dict:
        """
        JSON 파일을 읽어 skill_set을 추가하고 저장

        Args:
            input_path: 입력 JSON 파일 경로
            output_path: 출력 JSON 파일 경로

        Returns:
            처리 결과 통계
        """
        print(f"\n처리 중: {input_path.name}")

        # JSON 파일 읽기
        with open(input_path, 'r', encoding='utf-8') as f:
            jobs = json.load(f)

        # 각 채용 공고에 skill_set 추가
        total = len(jobs)
        processed = 0
        total_skills = 0

        for i, job in enumerate(jobs, 1):
            # title과 description을 합쳐서 분석
            title = job.get('title', '')
            description = job.get('description', '')
            combined_text = f"{title}\n\n{description}" if title else description

            skill_set = self.extract_skillset(combined_text)
            job['skill_set'] = skill_set

            if skill_set:
                processed += 1
                total_skills += len(skill_set)

            # 진행 상황 출력
            if i % 50 == 0 or i == total:
                print(f"  진행: {i}/{total} ({i/total*100:.1f}%)")

        # 결과 저장
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(jobs, f, ensure_ascii=False, indent=2)

        avg_skills = total_skills / processed if processed > 0 else 0
        print(f"  완료: {processed}/{total} 건에서 skill_set 추출")
        print(f"  평균 스킬 수: {avg_skills:.1f}개")

        return {
            'file': input_path.name,
            'total': total,
            'processed': processed,
            'total_skills': total_skills,
            'avg_skills': avg_skills,
            'output': output_path.name
        }


def main():
    """메인 실행 함수"""
    print("=" * 60)
    print("IT 채용 공고 Skill Set 추출 시작")
    print("=" * 60)

    # 경로 설정
    script_dir = Path(__file__).parent
    data_dir = script_dir / 'data'
    output_dir = script_dir / 'data_processed'
    output_dir.mkdir(exist_ok=True)

    # Skill Set Extractor 초기화
    extractor = SkillSetExtractor()

    # 모든 *_jobs.json 파일 처리
    json_files = sorted(list(data_dir.glob('*_jobs.json')))

    if not json_files:
        print(f"\n경고: {data_dir} 에서 *_jobs.json 파일을 찾을 수 없습니다.")
        return

    print(f"\n발견된 파일: {len(json_files)}개")
    for f in json_files:
        print(f"  - {f.name}")

    # 각 파일 처리
    results = []
    for json_file in json_files:
        output_file = output_dir / json_file.name
        result = extractor.process_json_file(json_file, output_file)
        results.append(result)

    # 최종 결과 요약
    print("\n" + "=" * 60)
    print("처리 완료 요약")
    print("=" * 60)

    total_jobs = sum(r['total'] for r in results)
    total_processed = sum(r['processed'] for r in results)
    total_skills_count = sum(r['total_skills'] for r in results)

    print(f"\n전체 채용 공고: {total_jobs:,}건")
    print(f"Skill Set 추출 성공: {total_processed:,}건 ({total_processed/total_jobs*100:.1f}%)")
    print(f"추출된 총 스킬 수: {total_skills_count:,}개")
    print(f"공고당 평균 스킬: {total_skills_count/total_processed:.1f}개")
    print(f"\n출력 디렉토리: {output_dir.absolute()}")

    print("\n파일별 상세:")
    for result in results:
        print(f"  {result['file']:20s}: {result['processed']:4d}/{result['total']:4d}건 "
              f"(평균 {result['avg_skills']:.1f}개)")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n오류 발생: {e}")
        import traceback
        traceback.print_exc()
