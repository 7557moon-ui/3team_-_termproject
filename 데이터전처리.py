"""서울 아파트 매매 실거래가(2024~2026) 전처리.

- 2025년 정제 코드와 같은 10개 열 및 표현 방식
- 해제사유발생일이 있는 거래 제외
- 계약년도보다 건축년도가 미래인 거래 제외 (이전 합의)
- 2026년 원본은 사용자가 10월 31일까지 준비한 파일이므로 날짜 상한 필터 없음
- 연도별 정제 CSV 및 통합 CSV 생성

사용법: 원본 CSV 3개와 이 파일을 같은 폴더에 놓고 python clean_2024_2026.py
Python 표준 라이브러리만 사용합니다.
"""
import csv
from collections import Counter
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / '정제결과_2024_2026'
INPUT_FILES = {
    2024: '아파트(매매)_실거래가_2024자료.csv',
    2025: '아파트(매매)_실거래가_2025자료.csv',
    2026: '아파트(매매)_실거래가_2026자료.csv',
}
OUTPUT_COLS = [
    'NO', '시군구', '단지명', '전용면적(㎡)', '계약년월일',
    '거래금액(만원)', '층', '매수자', '매도자', '건축년도',
]
REQUIRED_COLS = (set(OUTPUT_COLS) - {'계약년월일'}) | {'계약년월', '계약일', '해제사유발생일'}


def normalize_date(row, line_no, filename):
    ym = (row['계약년월'] or '').strip()
    day = (row['계약일'] or '').strip()
    try:
        return datetime.strptime(ym + day.zfill(2), '%Y%m%d').date()
    except ValueError as exc:
        raise ValueError(f'{filename}:{line_no} 잘못된 계약일: {ym}/{day}') from exc


def clean_one(year, input_path, output_path):
    stats = Counter()
    with input_path.open('r', encoding='cp949', newline='') as src, \
         output_path.open('w', encoding='utf-8-sig', newline='') as dst:
        reader = csv.DictReader(src)
        absent = REQUIRED_COLS - set(reader.fieldnames or ())
        if absent:
            raise ValueError(f'{input_path.name} 필수 컬럼 없음: {sorted(absent)}')
        writer = csv.DictWriter(dst, fieldnames=OUTPUT_COLS)
        writer.writeheader()
        for line_no, row in enumerate(reader, start=2):
            stats['원본'] += 1
            # 원본 데이터와 기존 2025 전처리의 공통 규칙
            if (row['해제사유발생일'] or '').strip() not in ('', '-'):
                stats['해제거래제외'] += 1
                continue
            contract_date = normalize_date(row, line_no, input_path.name)
            if contract_date.year != year:
                stats['해당연도외제외'] += 1
                continue
            built_str = (row['건축년도'] or '').strip()
            if built_str.isdecimal() and int(built_str) > contract_date.year:
                stats['미래건축년도제외'] += 1
                continue
            cleaned = {
                key: (row[key] or '').strip()
                for key in OUTPUT_COLS if key != '계약년월일'
            }
            cleaned['계약년월일'] = contract_date.isoformat()
            cleaned['거래금액(만원)'] = cleaned['거래금액(만원)'].replace(',', '').replace(' ', '')
            writer.writerow(cleaned)
            stats['저장'] += 1
    assert stats['원본'] == sum(v for k,v in stats.items() if k != '원본')
    return stats


def combine(paths, output_path):
    n = 0
    with output_path.open('w', encoding='utf-8-sig', newline='') as dst:
        writer = csv.DictWriter(dst, fieldnames=OUTPUT_COLS)
        writer.writeheader()
        for path in paths:
            with path.open('r', encoding='utf-8-sig', newline='') as src:
                for row in csv.DictReader(src):
                    writer.writerow(row)
                    n += 1
    return n


def main():
    OUT_DIR.mkdir(exist_ok=True)
    stats_by_year = {}
    output_paths = []
    for year, filename in INPUT_FILES.items():
        input_path = BASE_DIR / filename
        if not input_path.exists():
            raise FileNotFoundError(f'원본 CSV를 찾을 수 없음: {input_path}')
        output_path = OUT_DIR / f'{year}정제자료.csv'
        stats = clean_one(year, input_path, output_path)
        stats_by_year[year] = stats
        output_paths.append(output_path)
        print(f'{year}: 원본 {stats["원본"]:,} / 해제 제외 {stats["해제거래제외"]:,} / '
              f'미래 건축년도 제외 {stats["미래건축년도제외"]:,} / '
              f'저장 {stats["저장"]:,}')
    merged = OUT_DIR / '2024_2026통합정제자료.csv'
    total = combine(output_paths, merged)
    print(f'통합: {total:,}건 → {merged}')
    report = OUT_DIR / '전처리_건수요약.csv'
    keys = ['원본', '해제거래제외', '해당연도외제외', '미래건축년도제외', '저장']
    with report.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['연도', *keys])
        for year, stats in stats_by_year.items():
            w.writerow([year, *(stats[k] for k in keys)])
    print('완료:', OUT_DIR)


if __name__ == '__main__':
    main()
