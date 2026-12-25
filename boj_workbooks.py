"""백준 그룹 문제집 관리에 사용하는 Playwright 브라우저와 화면 조작."""

import os
import random
import re
import shutil
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
DATA_DIR = ROOT / ".algoriming"
PROFILE = Path(os.environ.get("LOCALAPPDATA", DATA_DIR)) / "algoriming" / "boj-profile"
SITE = "https://acmicpc.net"


class WorkbookError(Exception):
    pass


def group_id(legacy_key=None):
    value = os.getenv("BOJ_GROUP_ID") or (os.getenv(legacy_key) if legacy_key else "")
    if not value or not re.fullmatch(r"[1-9][0-9]*", value):
        raise WorkbookError(".env에 BOJ_GROUP_ID를 설정하세요.")
    return value


def login(group):
    """자동화 전용 프로필에서 사용자가 일반 Chrome으로 직접 로그인한다."""
    chrome = shutil.which("google-chrome") or shutil.which("chrome")
    if os.name == "nt":
        chrome = Path(os.environ["ProgramFiles"]) / "Google/Chrome/Application/chrome.exe"
    if not chrome:
        raise WorkbookError("Google Chrome 설치를 확인하세요.")
    subprocess.Popen([
        str(chrome), f"--user-data-dir={PROFILE}", "--no-first-run",
        "--no-default-browser-check", "--restore-last-session", f"{SITE}/group/workbook/{group}",
    ])
    print("Chrome에서 로그인 상태 유지를 선택해 로그인한 뒤 전용 창을 닫으세요.")


@contextmanager
def open_group(group, *, headless=False):
    with sync_playwright() as pw:
        context = pw.chromium.launch_persistent_context(
            PROFILE, channel="chrome", headless=headless, args=["--restore-last-session"],
        )
        try:
            page = context.new_page()
            page.set_default_timeout(1000 * int(os.getenv("BROWSER_TIMEOUT", "15")))
            workbooks = Workbooks(page, group)
            workbooks.goto(workbooks.list_path)
            for tab in context.pages:
                if tab != page:
                    tab.close()
            yield workbooks
        finally:
            context.close()


def run(command):
    try:
        command()
    except (WorkbookError, PlaywrightError, OSError, ValueError) as error:
        raise SystemExit(f"오류: {error}") from None


class Workbooks:
    def __init__(self, page, group):
        self.page = page
        self.group = group
        self.list_path = f"/group/workbook/{group}"
        self.view_prefix = f"/group/workbook/view/{group}/"

    def goto(self, path):
        response = self.page.goto(SITE + path, wait_until="domcontentloaded")
        self.check_url()
        if not response or not response.ok:
            status = response.status if response else "응답 없음"
            raise WorkbookError(f"{path} 페이지를 열 수 없습니다 ({status}).")
        if urlsplit(self.page.url).path.rstrip("/") != path.rstrip("/"):
            raise WorkbookError(f"{path} 대신 다른 화면이 열렸습니다. 그룹 권한을 확인하세요.")

    def check_url(self):
        url = urlsplit(self.page.url)
        if url.hostname != "acmicpc.net" or url.scheme != "https":
            raise WorkbookError("백준 이외의 사이트로 이동했습니다.")
        if url.path.startswith("/login"):
            raise WorkbookError("로그인이 필요합니다. update_workbooks.py --login 으로 다시 로그인하세요.")

    def pause(self):
        time.sleep(random.uniform(float(os.getenv("SLEEP_MIN", "1")), float(os.getenv("SLEEP_MAX", "4"))))

    def books(self):
        """목록 페이지에서 현재 그룹의 문제집 ID와 제목만 읽는다."""
        if self.page.url != SITE + self.list_path:
            self.goto(self.list_path)
        books = {}
        number = 1
        while True:
            links = self.page.locator(f'tbody a[href*="{self.view_prefix}"]').evaluate_all(
                "links => links.map(a => [a.pathname, a.innerText.trim()])"
            )
            if not links and self.page.locator("tbody tr td:nth-child(3) a").count():
                raise WorkbookError("문제집 목록 링크를 확인하지 못했습니다.")
            for path, title in links:
                book_id = path.removeprefix(self.view_prefix)
                if not book_id.isdecimal() or not title or book_id in books:
                    raise WorkbookError(f"목록에서 문제집을 식별할 수 없습니다. {path}")
                books[book_id] = title
            next_path = f"{self.list_path}/{number + 1}"
            if not self.page.locator(f'a[href$="{next_path}"]').count():
                break
            self.pause()
            self.goto(next_path)
            number += 1
        return books

    def read(self, book_id, title):
        self.goto(self.view_prefix + book_id)
        heading = self.page.locator(".content h1").filter(has_text=title)
        if heading.count() != 1 or heading.locator("span").first.inner_text().strip() != title:
            raise WorkbookError(f"문제집 제목이 변경되었습니다. {title}")
        quote = heading.locator("xpath=following-sibling::blockquote[1]")
        description = quote.evaluate("""node => {
            const copy = node.cloneNode(true);
            copy.querySelectorAll('div.pull-right, .btn, button').forEach(el => el.remove());
            const author = copy.querySelector('a[href^="/user/"]:last-child');
            if (author) {
                author.remove();
                return copy.textContent.trim().replace(/ -$/, '');
            }
            return copy.textContent.trim();
        }""")
        cells = self.page.locator(".content table tbody tr td:first-child").all_inner_texts()
        return description, [int(cell.strip()) for cell in cells]

    def edit(self, book_id, title):
        self.goto(self.view_prefix + book_id)
        path = f"/group/workbook/edit/{self.group}/{book_id}"
        if not self.page.locator(f'a[href$="{path}"]').count():
            raise WorkbookError(f"수정 링크를 찾지 못했습니다. 그룹 권한을 확인하세요. {title}")
        self.goto(path)
        form = WorkbookForm(self.page, path)
        if form.title.input_value() != title:
            raise WorkbookError(f"수정 화면의 제목이 다릅니다. {title}")
        return form

    def inspect(self, book_id, title):
        form = self.edit(book_id, title)
        return title, form.description.input_value(), form.numbers()

    def replace(self, book_id, current, new):
        form = self.edit(book_id, current[0])
        if (form.description.input_value(), form.numbers()) != current[1:]:
            raise WorkbookError(f"작업 중 문제집이 변경되었습니다. {current[0]}")
        form.save(*new)
        self.page.wait_for_url(SITE + self.view_prefix + book_id, wait_until="domcontentloaded")
        self.check_url()
        self.pause()
        if self.inspect(book_id, new[0]) != new:
            raise WorkbookError(f"저장된 내용이 다릅니다. {new[0]}")

    def create(self, title, description, numbers):
        path = f"/group/workbook/create/{self.group}"
        self.goto(path)
        WorkbookForm(self.page, path).save(title, description, numbers)
        self.page.wait_for_url(re.compile(re.escape(SITE + self.view_prefix) + r"[0-9]+$"), wait_until="domcontentloaded")
        self.check_url()
        book_id = self.page.url.split("/")[-1]
        if self.inspect(book_id, title) != (title, description, numbers):
            raise WorkbookError(f"생성된 내용이 다릅니다. {title}")

    def delete(self, book_id, title):
        self.edit(book_id, title)
        confirmed = []

        def confirm(dialog):
            if dialog.type == "prompt" and "삭제" in dialog.message:
                confirmed.append(True)
                dialog.accept("삭제합니다")
            else:
                dialog.dismiss()

        self.page.once("dialog", confirm)
        self.page.locator("#delete_button").click()
        self.page.wait_for_url(SITE + self.list_path, wait_until="domcontentloaded")
        self.check_url()
        if not confirmed or urlsplit(self.page.url).path.rstrip("/") != self.list_path:
            raise WorkbookError(f"삭제 결과를 확인할 수 없습니다. {title}")


class WorkbookForm:
    def __init__(self, page, path):
        self.page = page
        self.path = path
        self.problem = page.locator('input[name="problem"]')
        self.problem.wait_for()
        self.form = page.locator("form").filter(has=self.problem)
        self.title = self.form.locator('input[name="name"]')
        self.description = self.form.locator('input[name="comment"]')
        self.rows = self.form.locator("#problem-table > tbody > tr")
        self.submit = self.form.locator('button.btn-primary:not(#delete_button), input.btn-primary[type="submit"]')
        for field in (self.title, self.description, self.submit):
            if field.count() != 1 or not field.is_visible():
                raise WorkbookError(f"문제집 입력 양식을 확인하세요. {path}")

    def numbers(self):
        return [int(n) for n in self.rows.evaluate_all("rows => rows.map(r => r.dataset.problemId)")]

    def fill(self, title, description, numbers):
        self.title.fill(title)
        self.description.fill(description)
        for index in reversed(range(self.rows.count())):
            self.rows.nth(index).locator("td.problem-delete > a").click()
            self.rows.nth(index).wait_for(state="detached")
        for index, number in enumerate(numbers):
            self.problem.fill(str(number))
            self.problem.press("Enter")
            self.rows.nth(index).locator('td.problem-delete > a').wait_for()
        if (self.numbers() != numbers or self.title.input_value() != title
                or self.description.input_value() != description):
            raise WorkbookError(f"입력 내용이 일치하지 않아 저장하지 않았습니다. {title}")

    def save(self, title, description, numbers):
        self.fill(title, description, numbers)
        if self.page.url != SITE + self.path or not self.form.evaluate(
            "f => new URL(f.action).origin === location.origin && new URL(f.action).pathname === location.pathname"
        ):
            raise WorkbookError("저장 대상 주소가 다릅니다.")
        self.submit.click()
