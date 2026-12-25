"""CSV 순서의 역순으로 그룹 문제집을 생성한다."""

import csv
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from boj_workbooks import ROOT, WorkbookError, group_id, open_group, run


def main():
    source = ROOT / os.getenv("CSV_INPUT_PATH", "problemworkbooks_all_pages_edit.csv")
    books = []
    with source.open(encoding=os.getenv("CSV_ENCODING", "utf-8-sig"), newline="") as file:
        for row in csv.DictReader(file):
            title = (row.get("제목") or "").strip()
            numbers = [int(n) for n in (row.get("문제 목록") or "").split(",") if n.strip()]
            if not title or not numbers or min(numbers) < 1 or len(set(numbers)) != len(numbers):
                raise WorkbookError(f"CSV 제목과 문제 번호를 확인하세요. {title}")
            books.append((title, row.get("설명") or "", numbers))

    group = group_id("GROUP_ID_CREATE")
    if input(f"{group} 그룹에 {len(books)}개를 생성하려면 그룹 번호를 입력하세요. ").strip() != group:
        return
    with open_group(group) as site:
        for title, description, numbers in reversed(books):
            print(f"생성 중: {title}", flush=True)
            site.create(title, description, numbers)
            site.pause()


if __name__ == "__main__":
    run(main)
