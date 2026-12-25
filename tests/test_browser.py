"""운영 사이트에 연결하지 않고 새 Chrome 컨텍스트에서 저장 후 검증까지 실행한다."""

import sys
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from boj_workbooks import Workbooks, WorkbookError


FORM = """
<form method="post">
<input name="name" value="{title}"><input name="comment" value="{desc}">
<button class="btn-primary">수정하기</button>
<input name="problem">
<table id="problem-table"><tbody></tbody></table>
</form>
<script>
const form = document.forms[0], input = form.elements.problem;
function add(id) {{
  const row = document.querySelector('tbody').insertRow();
  row.dataset.problemId = id;
  row.innerHTML = '<td class="problem-delete"><a href="#">삭제</a></td>';
  row.querySelector('a').onclick = () => {{ row.remove(); return false; }};
}}
{numbers}.forEach(add);
input.onkeypress = e => {{
  if (e.key === 'Enter') {{ e.preventDefault(); add(input.value); input.value = ''; }}
}};
form.onsubmit = e => {{
  e.preventDefault();
  const data = new URLSearchParams(new FormData(form));
  document.querySelectorAll('tr').forEach(row => data.append('id', row.dataset.problemId));
  location.href = '/mock-save?' + data;
}};
</script>
"""


class BrowserTest(unittest.TestCase):
    def test_save_and_verify(self):
        self.saved = ("기존", "설명", [1000, 1001])
        edit = "/group/workbook/edit/1/2"
        view = "/group/workbook/view/1/2"

        def local_page(route):
            url = urlsplit(route.request.url)
            if url.path == edit:
                title, desc, numbers = self.saved
                return route.fulfill(content_type="text/html; charset=utf-8",
                                     body=FORM.format(title=title, desc=desc, numbers=numbers))
            if url.path == "/mock-save":
                data = parse_qs(url.query)
                self.saved = data["name"][0], data["comment"][0], list(map(int, data["id"]))
                return route.fulfill(content_type="text/html", body=f'<script>location.href="{view}"</script>')
            if url.path == view:
                return route.fulfill(content_type="text/html", body=f'<a href="{edit}">Edit</a>')
            route.abort()

        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome")
            page = browser.new_page(service_workers="block")
            page.route("**/*", local_page)
            page.set_default_timeout(3000)
            site = Workbooks(page, "1")
            site.pause = lambda: None
            previous = site.inspect("2", "기존")
            new = ("🥈새 제목", "새 설명", list(range(2001, 2008)))
            site.replace("2", previous, new)
            self.assertEqual(self.saved, new)
            with self.assertRaises(WorkbookError):
                site.replace("2", previous, new)
            browser.close()
