"""현재 그룹의 모든 문제집을 CSV로 내보낸다."""

import csv
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from boj_workbooks import ROOT, WorkbookError, group_id, open_group, run


def main():
    output = ROOT / os.getenv("CSV_OUTPUT_PATH", "problemworkbooks_all_pages.csv")
    rows = []
    with open_group(group_id("GROUP_ID_SOURCE")) as site:
        books = site.books()
        if not books:
            raise WorkbookError("내보낼 문제집이 없습니다.")
        for index, (book_id, title) in enumerate(books.items(), 1):
            print(f"[{index}/{len(books)}] {title}", flush=True)
            site.pause()
            description, numbers = site.read(book_id, title)
            rows.append((title, description, ", ".join(map(str, numbers))))

    with output.open("w", encoding=os.getenv("CSV_ENCODING", "utf-8-sig"), newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["제목", "설명", "문제 목록"])
        writer.writerows(rows)
    print(f"{len(rows)}개 저장 완료: {output}")


if __name__ == "__main__":
    run(main)
