import unittest

from gitgen.config import Convention
from gitgen.validate import cut, parse_json, polish, problems, to_draft

C = Convention()


class ValidateTest(unittest.TestCase):
    def test_good_commit(self):
        d = to_draft("commit", {"summary": ["s"], "title": "feat: 인사 함수 추가.", "body": ["- app.py 에 hello 추가"]}, C)
        self.assertEqual(d.title, "feat: 인사 함수 추가")          # 마침표 제거
        self.assertEqual(d.body, ["app.py 에 hello 추가"])          # 앞의 '- ' 정리
        self.assertEqual(problems(d, C), ([], []))

    def test_commit_rules(self):
        d = to_draft("commit", {"summary": [], "title": "인사 함수 추가 " + "가" * 80, "body": []}, C)
        errors, warns = problems(d, C)
        self.assertTrue(any("최대 72자" in e for e in errors))
        self.assertTrue(any("형식" in e for e in errors))
        self.assertTrue(any("불릿 0개" in e for e in errors))
        polished = polish(d, C)
        self.assertLessEqual(len(polished.title), 72)
        self.assertTrue(polished.title.startswith("chore: "))
        self.assertEqual(problems(polished, C)[0], [])
        self.assertTrue(polished.notes)

    def test_warn_over_50(self):
        d = to_draft("commit", {"summary": ["s"], "title": "feat: " + "a" * 50, "body": ["x"]}, C)
        errors, warns = problems(d, C)
        self.assertEqual(errors, [])
        self.assertTrue(warns)

    def test_pr_sections(self):
        d = to_draft("pr", {"summary": ["s"], "title": "feat: x", "why": ["a"], "what": [], "how_to_test": ["c"]}, C)
        errors, _ = problems(d, C)
        self.assertEqual(errors, ["PR 본문 'What' 섹션에 불릿이 없음"])
        self.assertEqual(polish(d, C).sections["What"], ["(검토 필요: 직접 채워 주세요)"])

    def test_pr_extra_section_required(self):
        conv = Convention(pr_extra_sections=["Checklist"])
        d = to_draft("pr", {"summary": ["s"], "title": "feat: x", "why": ["a"], "what": ["b"], "how_to_test": ["c"], "extra": []}, conv)
        errors, _ = problems(d, conv)
        self.assertEqual(errors, ["PR 본문 'Checklist' 섹션에 불릿이 없음"])
        self.assertEqual(polish(d, conv).sections["Checklist"], ["(검토 필요: 직접 채워 주세요)"])

    def test_parse_json_with_fence(self):
        self.assertEqual(parse_json('```json\n{"a": 1}\n```'), {"a": 1})
        with self.assertRaises(ValueError):
            parse_json("[1, 2]")

    def test_cut_keeps_words(self):
        self.assertEqual(cut("feat: add a very long title here", 20), "feat: add a very…")


if __name__ == "__main__":
    unittest.main()
