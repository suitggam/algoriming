import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "random-defense"))
import solvedac_api as api


class ProblemSelectionTests(unittest.TestCase):
    @patch.object(api, "fetch_problem_page")
    def test_requires_korean_title_on_boj(self, fetch):
        fetch.return_value = {
            "problems": [
                {
                    "tags": [],
                    "judgeIds": [
                        {"ojId": "boj", "problemId": "15594"},
                        {"ojId": "jungol", "problemId": "4056"},
                    ],
                    "titles": [
                        {"ojId": "boj", "language": "en"},
                        {"ojId": "jungol", "language": "ko"},
                    ],
                },
                {
                    "tags": [],
                    "judgeIds": [{"ojId": "boj", "problemId": "11332"}],
                    "titles": [
                        {"ojId": "boj", "language": "en"},
                        {"ojId": "boj", "language": "ko", "isOriginal": False},
                    ],
                },
            ],
            "pageSize": 2,
            "total": 2,
        }
        excluded = set()
        selected = api.select_boj_problems({}, "*s %ko oj:boj", set(), excluded, limit=1)
        self.assertEqual(selected, [11332])
        self.assertEqual(excluded, {11332})
