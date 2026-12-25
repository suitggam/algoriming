"""한국 시간 기준으로 한 그룹의 주간·월간 랜덤 디펜스 문제집을 갱신한다."""

import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import monthly_problem_selection as monthly
import weekly_problem_selection as weekly
from solvedac_api import SolvedAcError, load_credentials

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from boj_workbooks import DATA_DIR, WorkbookError, group_id, login, open_group, run


KST = timezone(timedelta(hours=9))
TIERS = {"s": "실버", "g": "골드"}
COUNTS = {"weekly": 7, "monthly": 100}
BOOK_IDS = {
    ("weekly", "s"): "86906", ("weekly", "g"): "86905",
    ("monthly", "s"): "86904", ("monthly", "g"): "86903",
}
MEDALS = {"s": "🥈", "g": "🥇"}


def periods(day, period):
    if period == "both":
        return list(COUNTS)
    if period != "auto":
        return [period]
    return [p for p, due in (("weekly", day.weekday() == 0), ("monthly", day.day == 1)) if due]


def edition(day, period, tier):
    if period == "weekly":
        start = day - timedelta(days=day.weekday())
        following = start + timedelta(days=7)
        stamp = f"{start:%Y-%m}-{(start.day - 1) // 7 + 1}"
        description = f"매주 월요일에 문제가 변경됩니다. 다음 변경 예정일 - {following.month}/{following.day}"
        label = "주간"
    else:
        start = day.replace(day=1)
        following = (start + timedelta(days=31)).replace(day=1)
        stamp = f"{start:%Y-%m}"
        description = f"매월 1일에 문제가 변경됩니다. 다음 변경 예정일 - {following:%m/%d}"
        label = "월간"
    return f"{MEDALS[tier]}{stamp} {label} {TIERS[tier]} 랜덤 디펜스 ({COUNTS[period]}문제)", description


def target(books, period, tier):
    stamp = r"\d{4}-\d{2}-[1-5] 주간" if period == "weekly" else r"\d{4}-\d{2} 월간"
    suffix = f"{TIERS[tier]} 랜덤 디펜스 ({COUNTS[period]}문제)"
    book_id = BOOK_IDS[period, tier]
    if not re.fullmatch(f"{MEDALS[tier]}{stamp} {re.escape(suffix)}", books.get(book_id, "")):
        raise WorkbookError(f"{book_id} 문제집 번호와 제목을 확인하세요. {suffix}")
    return book_id


def select(period, tier, previous):
    credentials = load_credentials()
    if period == "weekly":
        path = weekly.exclusion_path(tier)
        if not path.parent.is_dir():
            raise WorkbookError(f"제외 목록 폴더가 없습니다. {path.parent}")
        excluded = weekly.load_exclude_list(path).union(previous)
        numbers = weekly.select_problems(credentials, tier, TIERS[tier], excluded)
    else:
        results = monthly.select_problems(credentials, tier)
        numbers = [int(n) for group in results.values() for n in group]
    return sorted(numbers)


def validate(numbers, period):
    if (len(numbers) != COUNTS[period] or len(set(numbers)) != len(numbers)
            or any(type(n) is not int or n <= 0 for n in numbers)):
        raise WorkbookError(f"서로 다른 문제 {COUNTS[period]}개가 필요합니다.")


def record_weekly(tier, numbers):
    path = weekly.exclusion_path(tier)
    missing = set(numbers) - weekly.load_exclude_list(path)
    weekly.save_new_problems(path, missing)


def plan_update(group, book_id, period, tier, day, current):
    title, description = edition(day, period, tier)
    path = DATA_DIR / group / f"{period}-{tier}-{title.split()[0][1:]}.json"
    if path.exists():
        plan = json.loads(path.read_text(encoding="utf-8"))
        if plan["id"] != book_id or plan["title"] != title:
            raise WorkbookError(f"{title}의 기존 계획과 대상이 다릅니다. {path}")
        validate(plan["numbers"], period)
        if current == (title, description, plan["numbers"]):
            return None
        if list(current) != plan["previous"]:
            raise WorkbookError(f"{title} 계획 작성 후 사이트 내용이 변경되었습니다. {path}")
    elif current[0] == title:
        validate(current[2], period)
        return None
    else:
        if current[0].split()[0] > title.split()[0]:
            raise WorkbookError(f"사이트의 회차가 더 최신입니다. {current[0]}")
        numbers = select(period, tier, current[2])
        validate(numbers, period)
        plan = dict(id=book_id, title=title, previous=current, numbers=numbers)
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(path)
    return title, description, plan["numbers"]


def update(site, day, requested, *, check=False, apply=False):
    books = site.books()
    targets = [(p, t, target(books, p, t)) for p in requested for t in TIERS]
    pending = []
    for period, tier, book_id in targets:
        print(f"[{book_id}] {books[book_id]}", flush=True)
        current = site.inspect(book_id, books[book_id])
        if check:
            print(f"수정 화면 확인 완료 ({len(current[2])}문제)")
            continue
        new = plan_update(site.group, book_id, period, tier, day, current)
        if new is None:
            print("이미 해당 회차입니다. 건너뜁니다.")
            if apply and period == "weekly":
                record_weekly(tier, current[2])
            continue
        print(f"{new[0]}\n{new[1]}\n{new[2]}", flush=True)
        pending.append((period, tier, book_id, current, new))

    if not apply:
        print("백준과 주간 제외 목록은 변경하지 않았습니다.")
        return
    for period, tier, book_id, current, new in pending:
        site.replace(book_id, current, new)
        if period == "weekly":
            record_weekly(tier, new[2])
        print(f"저장 확인 완료: {new[0]}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--login", action="store_true", help="일반 Chrome에서 수동 로그인")
    mode.add_argument("--check", action="store_true", help="문제집과 수정 권한만 확인")
    mode.add_argument("--apply", action="store_true", help="계획을 백준에 저장")
    parser.add_argument("--period", choices=["auto", "both", *COUNTS], help="기본값은 자동 일정, 점검 시 전체")
    parser.add_argument("--show", action="store_true", help="브라우저 창 표시")
    args = parser.parse_args()
    group = group_id()
    if group != "22701":
        raise WorkbookError("랜덤 디펜스 갱신은 22701 그룹 전용입니다.")
    if args.login:
        login(group)
        return
    day = datetime.now(KST).date()
    requested = periods(day, args.period or ("both" if args.check else "auto"))
    print(f"{day} KST / 그룹 {group} / {', '.join(requested) or '오늘은 갱신 일정이 없습니다.'}", flush=True)
    if requested:
        with open_group(group, headless=not args.show) as site:
            try:
                update(site, day, requested, check=args.check, apply=args.apply)
            except SolvedAcError as error:
                raise WorkbookError(str(error)) from error


if __name__ == "__main__":
    run(main)
