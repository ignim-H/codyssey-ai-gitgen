"""CLI 끝까지 흐름: Git 수집 → 안전 처리 → (가짜) Gemini 호출 → 검증 → 출력."""

import json
import os
import unittest
from unittest import mock

from support import RepoTest, gemini_reply, git

GOOD_COMMIT = {"summary": ["hello 가 'hello' 를 돌려주도록 바꿈"], "title": "fix: hello 반환값을 hello 로 수정",
               "body": ["app.py 의 hello() 반환 문자열 변경"]}
GOOD_PR = {"summary": ["인사 기능 추가"], "title": "feat: 이름을 받아 인사하는 greet 추가",
           "why": ["이름별 인사 문구가 필요"], "what": ["greet.py 에 greet(name) 추가"], "how_to_test": ["`python -c \"import greet\"`"]}


class CommitTest(RepoTest):
    def change(self) -> None:
        self.write("app.py", "def hello():\n    return 'hello'\n")

    def test_commit_happy_path_one_call(self):
        self.change()
        self.fake.replies = [gemini_reply(GOOD_COMMIT)]
        code, out, err = self.cli("commit")
        self.assertEqual(code, 0, err)
        self.assertIn("[INFO] Git status 수집 완료: 1개 파일 변경 감지", out)
        self.assertIn("--- Commit Message", out)
        self.assertIn("fix: hello 반환값을 hello 로 수정\n\n- app.py 의 hello() 반환 문자열 변경", out)
        self.assertIn("API 호출 1회", out)
        req = self.fake.requests[0]
        self.assertIn("/v1beta/models/gemini-3.5-flash-lite:generateContent", req["path"])
        self.assertEqual(req["body"]["generationConfig"]["thinkingConfig"], {"thinkingLevel": "minimal"})
        self.assertNotIn("test-key-not-real", req["path"])                     # 키는 URL 에 없음
        self.assertEqual(req["headers"]["x-goog-api-key"], "test-key-not-real")  # 헤더로만
        self.assertTrue(req["headers"]["user-agent"].startswith("ai-gitgen/"))
        cfg = req["body"]["generationConfig"]
        self.assertEqual((cfg["temperature"], cfg["maxOutputTokens"], cfg["responseMimeType"]), (0.3, 1024, "application/json"))

    def test_options_change_request(self):
        self.change()
        self.fake.replies = [gemini_reply(GOOD_COMMIT)]
        code, _, err = self.cli("commit", "-model", "gemini-x-test", "-temperature", "0.9", "-max-tokens", "300")
        self.assertEqual(code, 0, err)
        req = self.fake.requests[0]
        self.assertIn("models/gemini-x-test:", req["path"])
        self.assertEqual(req["body"]["generationConfig"]["temperature"], 0.9)
        self.assertEqual(req["body"]["generationConfig"]["maxOutputTokens"], 300)
        self.assertNotIn("thinkingConfig", req["body"]["generationConfig"])

    def test_invalid_output_is_regenerated_once(self):
        self.change()
        bad = {"summary": ["s"], "title": "hello 반환값 수정", "body": []}
        self.fake.replies = [gemini_reply(bad), gemini_reply(GOOD_COMMIT)]
        code, out, _ = self.cli("commit")
        self.assertEqual(code, 0)
        self.assertIn("1회 재생성", out)
        self.assertIn("API 호출 2회", out)
        second = self.fake.requests[1]["body"]["contents"]
        self.assertEqual([c["role"] for c in second], ["user", "model", "user"])
        self.assertIn("규칙을 어겼다", second[2]["parts"][0]["text"])

    def test_no_retry_polishes_instead(self):
        self.change()
        self.fake.replies = [gemini_reply({"summary": ["s"], "title": "hello 반환값 수정 " + "가" * 80, "body": ["a"]})]
        code, out, _ = self.cli("commit", "--no-retry")
        self.assertEqual(code, 0)
        self.assertEqual(len(self.fake.requests), 1)
        self.assertIn("[다듬음]", out)
        title = out.split("--- Commit Message")[1].splitlines()[1]
        self.assertLessEqual(len(title), 72)

    def test_no_changes(self):
        code, out, _ = self.cli("commit")
        self.assertEqual(code, 0)
        self.assertIn("변경 사항이 없습니다", out)
        self.assertEqual(self.fake.requests, [])

    def test_missing_key(self):
        self.change()
        with mock.patch.dict(os.environ, {"AI_API_KEY": "", "GEMINI_API_KEY": ""}):
            code, _, err = self.cli("commit")
        self.assertEqual(code, 4)
        self.assertIn("AI_API_KEY 환경변수가 설정되지 않았습니다", err)
        self.assertEqual(self.fake.requests, [])

    def test_dry_run_calls_nothing_and_masks(self):
        self.write("app.py", "KEY = 'AIzaSyA1234567890abcdefghijklmnopqrstuv'\n")
        code, out, _ = self.cli("commit", "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("[MASKED:google_api_key]", out)
        self.assertNotIn("AIzaSyA123", out)
        self.assertIn("호출 0회", out)
        self.assertEqual(self.fake.requests, [])

    def test_safe_mode_off_sends_raw(self):
        self.write("app.py", "mail = 'kim@example.com'\n")
        self.fake.replies = [gemini_reply(GOOD_COMMIT)]
        code, out, _ = self.cli("commit", "--no-safe-mode")
        self.assertIn("안전 모드 OFF", out)
        self.assertIn("kim@example.com", json.dumps(self.fake.requests[0]["body"], ensure_ascii=False))

    def test_save_for_git_commit_F(self):
        self.change()
        self.fake.replies = [gemini_reply(GOOD_COMMIT)]
        code, _, _ = self.cli("commit", "--save", "msg.txt")
        self.assertEqual(code, 0)
        self.assertEqual((self.repo / "msg.txt").read_text(encoding="utf-8"),
                         "fix: hello 반환값을 hello 로 수정\n\n- app.py 의 hello() 반환 문자열 변경\n")

    def test_api_errors_have_cause_and_hint(self):
        cases = [
            ((400, {"error": {"code": 400, "message": "API key not valid. Please pass a valid API key.", "status": "INVALID_ARGUMENT"}}), "API 키가 올바르지 않습니다"),
            ((403, {"error": {"code": 403, "message": "Permission denied", "status": "PERMISSION_DENIED"}}), "권한 문제"),
            ((404, {"error": {"code": 404, "message": "models/x is not found", "status": "NOT_FOUND"}}), "모델 이름"),
            ((429, {"error": {"code": 429, "message": "Resource has been exhausted", "status": "RESOURCE_EXHAUSTED"}}), "호출 한도 초과"),
            ((503, {"error": {"code": 503, "message": "The model is overloaded", "status": "UNAVAILABLE"}}), "서버가 바쁩니다"),
        ]
        self.change()
        for reply, hint in cases:
            with self.subTest(status=reply[0]):
                self.fake.replies = [reply] * 3          # 429/503 은 2번 더 보내므로 같은 오류를 3번 준비
                code, _, err = self.cli("commit")
                self.assertEqual(code, 5)
                self.assertIn(f"HTTP {reply[0]}", err)
                self.assertIn(hint, err)
                self.assertNotIn("Traceback", err)

    def test_busy_server_is_retried_then_succeeds(self):
        self.change()
        busy = (503, {"error": {"code": 503, "message": "This model is currently experiencing high demand.", "status": "UNAVAILABLE"}})
        self.fake.replies = [busy, gemini_reply(GOOD_COMMIT)]
        code, out, err = self.cli("commit")
        self.assertEqual(code, 0, err)
        self.assertEqual(len(self.fake.requests), 2)
        self.assertIn("[WARN] AI 서버가 바쁩니다 (HTTP 503)", err)
        self.assertIn("API 호출 1회", out)
        self.assertIn("서버 과부하로 1번 다시 보냄", out)

    def test_busy_server_gives_up_after_two_retries(self):
        self.change()
        busy = (503, {"error": {"code": 503, "message": "overloaded", "status": "UNAVAILABLE"}})
        self.fake.replies = [busy, busy, busy, gemini_reply(GOOD_COMMIT)]
        code, _, err = self.cli("commit")
        self.assertEqual(code, 5)
        self.assertEqual(len(self.fake.requests), 3)     # 처음 1번 + 재시도 2번, 그 이상은 보내지 않음
        self.assertEqual(err.count("[WARN]"), 2)
        self.assertIn("자동 재시도(2번)도 실패", err)

    def test_non_busy_error_is_not_retried(self):
        self.change()
        self.fake.replies = [(404, {"error": {"code": 404, "message": "models/x is not found", "status": "NOT_FOUND"}})] * 2
        code, _, err = self.cli("commit")
        self.assertEqual(code, 5)
        self.assertEqual(len(self.fake.requests), 1)
        self.assertNotIn("[WARN]", err)

    def test_max_tokens_empty_output(self):
        self.change()
        self.fake.replies = [gemini_reply("", finish="MAX_TOKENS")]
        code, _, err = self.cli("commit")
        self.assertEqual(code, 5)
        self.assertIn("--max-tokens", err)

    def test_truncated_json_at_max_tokens(self):
        self.change()
        self.fake.replies = [gemini_reply('{"summary": ["단어', finish="MAX_TOKENS")]
        code, _, err = self.cli("commit", "-max-tokens", "64")
        self.assertEqual(code, 5)
        self.assertIn("max_tokens=64", err)
        self.assertEqual(len(self.fake.requests), 1)   # 잘린 응답은 재생성하지 않고 원인을 알려 준다

    def test_network_error_and_timeout(self):
        self.change()
        with mock.patch("gitgen.llm.API_BASE", "http://127.0.0.1:9"):
            code, _, err = self.cli("commit")
        self.assertEqual(code, 5)
        self.assertIn("연결하지 못했습니다", err)
        self.fake.replies = ["hang"]
        code, _, err = self.cli("commit", "--timeout", "1")
        self.assertEqual(code, 5)
        self.assertIn("타임아웃", err)

    def test_usage_errors(self):
        self.assertEqual(self.cli("commit", "--temperature", "3")[0], 2)
        self.assertEqual(self.cli("commit", "--nope")[0], 2)

    def test_not_root(self):
        (self.repo / "sub").mkdir()
        code, _, err = self.cli("commit", cwd=self.repo / "sub")
        self.assertEqual(code, 3)
        self.assertIn("루트", err)


class PrTest(RepoTest):
    def setUp(self) -> None:
        super().setUp()
        git(self.repo, "checkout", "-q", "-b", "feature/greet")
        self.write("greet.py", "def greet(name):\n    return f'hi {name}'\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "feat: greet")

    def test_pr_template(self):
        self.fake.replies = [gemini_reply(GOOD_PR)]
        code, out, err = self.cli("pr", "--base", "main", "--why", "이름별 인사가 필요해서")
        self.assertEqual(code, 0, err)
        self.assertIn("[INFO] 현재 브랜치: feature/greet", out)
        body = out.split("--- PR Body")[1]
        for header in ("## Why\n- ", "## What\n- ", "## How to Test\n- "):
            self.assertIn(header, body)
        self.assertIn("이름별 인사가 필요해서", self.fake.requests[0]["body"]["contents"][0]["parts"][0]["text"])
        self.assertEqual(self.fake.requests[0]["body"]["generationConfig"]["maxOutputTokens"], 2048)

    def test_pr_missing_section_regenerated(self):
        bad = dict(GOOD_PR, how_to_test=[])
        self.fake.replies = [gemini_reply(bad), gemini_reply(GOOD_PR)]
        code, out, _ = self.cli("pr")
        self.assertEqual(code, 0)
        self.assertEqual(len(self.fake.requests), 2)
        self.assertIn("'How to Test' 섹션에 불릿이 없음", out)

    def test_empty_extra_section_is_regenerated(self):
        self.write(".ai-gitgen.json", json.dumps({"name": "팀 컨벤션", "commit": {"types": ["Feat", "Fix"]},
                                                  "pr": {"extra_sections": ["Checklist"]}}, ensure_ascii=False))
        empty = dict(GOOD_PR, title="Feat: greet 추가", extra=[])
        fixed = dict(GOOD_PR, title="Feat: greet 추가", extra=["테스트 통과 확인"])
        self.fake.replies = [gemini_reply(empty), gemini_reply(fixed)]
        code, out, _ = self.cli("pr")
        self.assertEqual(code, 0)
        self.assertEqual(len(self.fake.requests), 2)
        self.assertIn("'Checklist' 섹션에 불릿이 없음", out)
        self.assertIn("## Checklist\n- 테스트 통과 확인", out)

    def test_convention_file(self):
        self.write(".ai-gitgen.json", json.dumps({"name": "팀 컨벤션", "commit": {"types": ["Feat", "Fix", "Docs"], "format": "<Type>: <요약>"},
                                                  "pr": {"extra_sections": ["Checklist"]}}, ensure_ascii=False))
        reply = dict(GOOD_PR, title="Feat: greet 추가", extra=["테스트 통과 확인"])
        self.fake.replies = [gemini_reply(reply)]
        code, out, _ = self.cli("pr")
        self.assertEqual(code, 0)
        self.assertIn("컨벤션: 팀 컨벤션", out)
        self.assertIn("## Checklist\n- 테스트 통과 확인", out)
        system = self.fake.requests[0]["body"]["systemInstruction"]["parts"][0]["text"]
        self.assertIn("Feat, Fix, Docs", system)


if __name__ == "__main__":
    unittest.main()
