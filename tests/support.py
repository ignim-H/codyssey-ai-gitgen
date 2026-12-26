"""테스트 도우미: 임시 Git 저장소, 가짜 Gemini 서버, CLI 실행."""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

PROJECT = Path(__file__).resolve().parent.parent


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True, encoding="utf-8").stdout


def gemini_reply(payload: dict | str, finish: str = "STOP", usage: tuple[int, int] = (120, 40)) -> tuple[int, dict]:
    text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
    return 200, {
        "candidates": [{"content": {"role": "model", "parts": [{"text": text}]}, "finishReason": finish}],
        "usageMetadata": {"promptTokenCount": usage[0], "candidatesTokenCount": usage[1], "totalTokenCount": sum(usage)},
        "modelVersion": "fake-gemini",
    }


class FakeGemini:
    """generateContent 요청을 받아 기록하고, 준비해 둔 응답을 순서대로 돌려준다."""

    def __init__(self) -> None:
        self.replies: list[tuple[int, dict] | str] = []
        self.requests: list[dict] = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                fake.requests.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "body": body})
                reply = fake.replies.pop(0) if fake.replies else (500, {"error": {"message": "no reply queued"}})
                if reply == "hang":
                    import time
                    time.sleep(3)
                    reply = gemini_reply({"title": "x"})
                status, data = reply  # type: ignore[misc]
                raw = json.dumps(data).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *args: object) -> None:
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


class RepoTest(unittest.TestCase):
    """테스트마다 새 Git 저장소 + 가짜 Gemini 서버."""

    def setUp(self) -> None:
        self.repo = Path(tempfile.mkdtemp(prefix="gitgen_test_"))
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.email", "test@example.com")
        git(self.repo, "config", "user.name", "tester")
        (self.repo / "app.py").write_text("def hello():\n    return 'hi'\n", encoding="utf-8")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "init")
        self.fake = FakeGemini()
        self.env = mock.patch.dict(os.environ, {"AI_API_KEY": "test-key-not-real"}, clear=False)
        self.env.start()
        self.base = mock.patch("gitgen.llm.API_BASE", self.fake.url)
        self.base.start()
        self.waits = mock.patch("gitgen.llm.BUSY_WAITS", (0.0, 0.0))   # 테스트에서는 재시도 대기 없이
        self.waits.start()

    def tearDown(self) -> None:
        self.waits.stop()
        self.base.stop()
        self.env.stop()
        self.fake.close()
        shutil.rmtree(self.repo, ignore_errors=True)

    def write(self, name: str, text: str) -> None:
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def cli(self, *args: str, cwd: Path | None = None) -> tuple[int, str, str]:
        from gitgen.cli import main
        out, err = io.StringIO(), io.StringIO()
        old = Path.cwd()
        os.chdir(cwd or self.repo)
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = main(list(args))
        finally:
            os.chdir(old)
        return code, out.getvalue(), err.getvalue()
