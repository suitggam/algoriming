# 랜덤 디펜스 운영

저장소 루트에서 WSL Bash로 실행한다. Windows Python 3.12와 설치된 Google Chrome을 사용한다.

| 한국 시간 기준 일정 | 실버 문제집 | 골드 문제집 | 각 문제 수 |
| --- | --- | --- | --- |
| 매주 월요일 | [86906](https://acmicpc.net/group/workbook/view/22701/86906) | [86905](https://acmicpc.net/group/workbook/view/22701/86905) | 7 |
| 매월 1일 | [86904](https://acmicpc.net/group/workbook/view/22701/86904) | [86903](https://acmicpc.net/group/workbook/view/22701/86903) | 100 |

1일이 월요일이면 네 개를 모두 갱신한다. 주차는 해당 월의 몇 번째 월요일인지로 정한다. 해당 회차 제목이 이미 적용된 문제집은 건너뛴다.

## 처음 설정하거나 로그인이 풀렸을 때

1. 처음 설치할 때 `py.exe -3.12 -m pip install -r requirements.txt`를 실행한다. 루트의 `.env.example`을 참고해 `.env`에 `BOJ_GROUP_ID=22701`, solved.ac v4의 `SOLVEDAC_CLIENT_ID`와 `SOLVEDAC_CLIENT_SECRET`을 설정한다.
2. 아래 첫 명령으로 열린 전용 Chrome에서 **로그인 상태 유지**를 체크하고 직접 로그인한다. 그룹 문제집 목록을 확인하고 전용 창을 닫는다. 자동 입력 방지 안내가 뜨면 백준 안내에 따라 VPN이나 확장 프로그램, 네트워크를 확인한다.
3. 두 번째 명령으로 네 문제집의 번호, 제목과 수정 화면을 확인한다. 이 명령은 문제를 선정하거나 저장하지 않는다.

```bash
py.exe -3.12 -X utf8 -u ./random-defense/update_workbooks.py --login
py.exe -3.12 -X utf8 -u ./random-defense/update_workbooks.py --check
```

전용 프로필은 Windows의 `%LOCALAPPDATA%\algoriming\boj-profile`에 있다. 로그인 정보가 있으므로 공유하지 않는다. 백준 비밀번호는 코드나 환경 파일에 입력하지 않는다. 점검 중 브라우저를 보려면 `--show`를 추가한다.

## 선정과 반영

```bash
# 오늘 일정에 맞춰 선정 결과만 미리 보기
py.exe -3.12 -X utf8 -u ./random-defense/update_workbooks.py

# 오늘 일정에 맞춰 운영 문제집에 실제 저장
py.exe -3.12 -X utf8 -u ./random-defense/update_workbooks.py --apply
```

- 기본값은 한국 시간 기준 당일 일정이다. 월요일이나 1일을 놓쳤다면 `--period weekly`, `--period monthly`, `--period both` 중 하나를 추가해 **현재 회차**를 지정한다. 아무 날짜에나 다음 회차를 미리 적용하는 옵션은 없다.
- 선정 결과는 `.algoriming/22701/`에 회차별 JSON으로 저장한다. 미리보기와 재실행은 같은 계획을 사용한다. 제목·설명·문제 목록이 계획 작성 후 바뀌었다면 사이트와 해당 파일을 비교한 뒤 처리한다.
- 각 문제집을 저장한 뒤 수정 화면을 다시 열어 검증한다. 주간 제외 파일은 반영이 확인된 문제에 대해서만 갱신한다. 일부만 성공한 경우 같은 회차로 다시 실행한다. 이미 끝난 문제집은 건너뛴다.
- 기존 `weekly_problem_selection.py`는 실행 시 즉시 제외 파일에 추가하므로 자동 갱신 미리보기에는 `update_workbooks.py`를 사용한다.

## 선택 사항인 Windows 예약 작업

첫 명령은 등록할 내용을 보여준다. 두 번째 명령을 실행하면 점검 통과 후 매일 한국 시간 00시 10분에 일정을 확인하고 해당 날짜에 **실제로 저장**한다. 실행 시각은 `--at 08:00`처럼 변경할 수 있다.

```bash
py.exe -3.12 -X utf8 ./random-defense/register_task.py
py.exe -3.12 -X utf8 ./random-defense/register_task.py --register
```

예약 이름은 `Algoriming-Random-Defense`이다. Windows 작업 스케줄러에서 마지막 실행 결과를 확인하거나 사용을 중지할 수 있다. 실행 시 PC가 깨어 있고 등록한 Windows 사용자가 로그인되어 있어야 한다. 저장소 경로와 WSL, 네트워크에 접근할 수 있어야 한다. 로그인 만료 시 위의 로그인과 점검을 반복한다.

## 일괄 관리 도구

- `group-make/list_copy.py`는 문제집을 `CSV_OUTPUT_PATH`에 내보낸다.
- `group-make/list_make.py`는 그룹 번호 확인 후 `CSV_INPUT_PATH`의 역순으로 새 문제집을 생성한다.
- `group-delete/list_delete.py`는 그룹 전체 삭제용이다. 확인 문구를 입력하면 목록에 있는 모든 문제집이 삭제된다. **정기 갱신에는 이 세 도구를 사용하지 않는다.**

로컬 테스트는 `py.exe -3.12 -X utf8 -m unittest discover -s tests -v`로 실행한다.
