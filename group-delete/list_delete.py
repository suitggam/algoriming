"""명시적으로 확인한 그룹의 문제집을 삭제한다. 랜덤 디펜스 갱신에는 사용하지 않는다."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from boj_workbooks import group_id, open_group, run


def main():
    group = group_id("GROUP_ID_TARGET")
    with open_group(group) as site:
        books = site.books()
        if not books:
            print("문제집을 찾지 못했습니다.")
            return
        confirm = f"{group} 전체 삭제"
        print(f"{group} 그룹 문제집 {len(books)}개를 모두 삭제합니다. 복구할 수 없습니다.")
        if input(f"계속하려면 '{confirm}'를 입력하세요. ").strip() != confirm:
            return
        for book_id, title in books.items():
            site.delete(book_id, title)
            print(f"삭제 완료: {title}", flush=True)
            site.pause()


if __name__ == "__main__":
    run(main)
