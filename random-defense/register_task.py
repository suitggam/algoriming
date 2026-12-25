"""Windows 작업 스케줄러 등록 명령을 미리 보거나 명시적으로 실행한다."""

import argparse
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--at", default="00:10", help="한국 시간 HH:MM")
    parser.add_argument("--register", action="store_true", help="점검 후 실제 자동 갱신 작업 등록")
    args = parser.parse_args()
    if os.name != "nt" or datetime.now().astimezone().utcoffset() != timedelta(hours=9):
        parser.error("한국 시간으로 설정된 Windows에서 실행하세요.")
    try:
        at = datetime.strptime(args.at, "%H:%M").strftime("%H:%M")
    except ValueError:
        parser.error("시각은 00:00부터 23:59까지 HH:MM으로 입력하세요.")

    script = Path(__file__).resolve().with_name("update_workbooks.py")
    python = [sys.executable, "-X", "utf8", "-u", str(script)]
    action = subprocess.list2cmdline([*python, "--apply"])
    command = [
        "schtasks.exe", "/Create", "/TN", "Algoriming-Random-Defense",
        "/SC", "DAILY", "/ST", at, "/IT", "/TR", action,
    ]
    print(f"매일 {at} KST에 실행해 월요일과 매월 1일에만 22701 그룹을 갱신합니다.")
    print(action)
    if not args.register:
        print("미리보기입니다. 예약 작업을 등록하지 않았습니다.")
        return
    subprocess.run([*python, "--check"], check=True)
    subprocess.run(command, check=True)


if __name__ == "__main__":
    main()
