import io
import sys
import unittest
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "random-defense"))
import update_workbooks as updater


class UpdateTests(unittest.TestCase):
    def test_schedule_and_year_change(self):
        self.assertEqual(updater.periods(date(2026, 12, 26), "auto"), [])
        self.assertEqual(updater.periods(date(2026, 12, 28), "auto"), ["weekly"])
        self.assertEqual(updater.periods(date(2027, 1, 1), "auto"), ["monthly"])
        self.assertEqual(updater.periods(date(2027, 2, 1), "auto"), ["weekly", "monthly"])
        weekly = updater.edition(date(2027, 1, 1), "weekly", "s")
        self.assertEqual(weekly[0], "🥈2026-12-4 주간 실버 랜덤 디펜스 (7문제)")
        self.assertTrue(weekly[1].endswith("1/4"))
        self.assertTrue(updater.edition(date(2026, 12, 1), "monthly", "g")[1].endswith("01/01"))

    def test_wrong_target_and_invalid_counts(self):
        title, _ = updater.edition(date(2026, 12, 21), "weekly", "s")
        for books in ({"1": title}, {"86906": title.replace("실버", "골드")}):
            with self.assertRaises(updater.WorkbookError):
                updater.target(books, "weekly", "s")
        for numbers in ([1] * 7, list(range(1, 7)), list(range(7))):
            with self.assertRaises(updater.WorkbookError):
                updater.validate(numbers, "weekly")

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.enterContext(patch.object(updater, "DATA_DIR", root))
        self.enterContext(patch.object(updater.weekly, "exclusion_path", side_effect=lambda t: root / t))
        self.enterContext(redirect_stdout(io.StringIO()))
        self.day = date(2027, 2, 1)
        self.site = Mock(group="22701")
        self.current = {
            key: (*updater.edition(date(2027, 1, 25), p, t), list(range(1, updater.COUNTS[p] + 1)))
            for (p, t), key in updater.BOOK_IDS.items()
        }
        self.site.books.side_effect = lambda: {k: v[0] for k, v in self.current.items()}
        self.site.inspect.side_effect = lambda key, title: self.current[key]
        self.site.replace.side_effect = lambda key, old, new: self.current.update({key: new})
        self.select = self.enterContext(patch.object(updater, "select"))
        self.select.side_effect = lambda p, t, old: [n + 1000 for n in old]

    def test_preview_retry_and_history(self):
        for _ in range(2):
            updater.update(self.site, self.day, ["weekly", "monthly"])
        self.assertEqual(self.select.call_count, 4)
        self.site.replace.assert_not_called()
        path = updater.weekly.exclusion_path("s")
        self.assertFalse(path.exists())
        for _ in range(2):
            updater.update(self.site, self.day, ["weekly", "monthly"], apply=True)
        self.assertEqual(self.site.replace.call_count, 4)
        self.assertEqual(self.select.call_count, 4)
        self.assertEqual(path.read_text().split(", "), list(map(str, range(1001, 1008))))

    def test_changed_source_stops_before_any_write(self):
        updater.update(self.site, self.day, ["weekly"])
        self.current["86905"][2][0] = 50
        with self.assertRaises(updater.WorkbookError):
            updater.update(self.site, self.day, ["weekly"], apply=True)
        self.site.replace.assert_not_called()

    def test_failed_publish_does_not_add_history(self):
        self.site.replace.side_effect = updater.WorkbookError("저장 실패")
        with self.assertRaises(updater.WorkbookError):
            updater.update(self.site, self.day, ["weekly"], apply=True)
        self.assertFalse(updater.weekly.exclusion_path("s").exists())
