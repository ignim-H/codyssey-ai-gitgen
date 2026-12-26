"""실제 실행 기록 만들기 (진짜 AI API 호출): 예제 저장소를 만들고 여러 상황에서 CLI 를 실행해 docs/run-examples.md 에 원문 그대로 적는다.

    AI_API_KEY 를 환경변수로 설정한 뒤:  python scripts/demo.py
    - 호출 수: 약 8회 (무료 한도를 넘지 않게 호출 사이에 8초씩 쉼)
    - 키 값은 어디에도 출력하지 않는다 (출력에 키가 섞이면 가린 뒤 기록)
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "run-examples.md"
PAUSE = float(os.environ.get("DEMO_PAUSE", "8"))
KEY = os.environ.get("AI_API_KEY") or os.environ.get("GEMINI_API_KEY") or ""

BASE_CODE = '''"""단어 수 세기 도구."""


def count_words(text):
    return len(text.split())


def main():
    import sys
    print(count_words(sys.stdin.read()))


if __name__ == "__main__":
    main()
'''

CHANGED_CODE = '''"""단어 수 세기 도구."""

import re

WORD_RE = re.compile(r"[\\w']+")


def count_words(text: str) -> int:
    """구두점은 단어로 세지 않는다. 'Hello, world!' → 2"""
    return len(WORD_RE.findall(text))


def top_words(text: str, n: int = 3) -> list[tuple[str, int]]:
    """가장 많이 나온 단어 n개 (대소문자 무시)."""
    counts: dict[str, int] = {}
    for word in WORD_RE.findall(text.lower()):
        counts[word] = counts.get(word, 0) + 1
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n]


def main() -> None:
    import sys
    text = sys.stdin.read()
    print(count_words(text))
    for word, count in top_words(text):
        print(f"{word}\\t{count}")


if __name__ == "__main__":
    main()
'''

TEST_CODE = '''import unittest

from wordcount import count_words, top_words


class WordCountTest(unittest.TestCase):
    def test_punctuation_is_not_a_word(self):
        self.assertEqual(count_words("Hello, world!"), 2)

    def test_top_words(self):
        self.assertEqual(top_words("a b a c a b", 2), [("a", 3), ("b", 2)])


if __name__ == "__main__":
    unittest.main()
'''

SECRET_CHANGE = '''"""설정 (예제용 가짜 값)."""

GEMINI_KEY = "AIzaSyFAKE00000000000000000000000000000"
ADMIN_EMAIL = "admin@example.com"
SUPPORT_PHONE = "010-1234-5678"
db_password = "fake-password-1234"
'''


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def make_repo() -> Path:
    repo = Path(tempfile.mkdtemp(prefix="gitgen_demo_")) / "wordcount"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "demo@example.com")
    git(repo, "config", "user.name", "demo")
    (repo / "wordcount.py").write_text(BASE_CODE, encoding="utf-8")
    (repo / "README.md").write_text("# wordcount\n\n표준 입력의 단어 수를 센다.\n", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "init: 단어 수 세기")
    return repo


def run(repo: Path, args: list[str], env_extra: dict[str, str] | None = None, drop_key: bool = False) -> tuple[str, int]:
    env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1", **(env_extra or {})}
    if drop_key:
        env.pop("AI_API_KEY", None)
        env.pop("GEMINI_API_KEY", None)
    proc = subprocess.run([sys.executable, str(ROOT / "main.py"), *args], cwd=repo, env=env, text=True, encoding="utf-8",
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
    out = proc.stdout
    if KEY:
        out = out.replace(KEY, "[키 값 숨김]")
    return out.rstrip(), proc.returncode


def block(title: str, cmd: str, out: str, code: int, note: str = "") -> list[str]:
    lines = [f"### {title}", ""]
    if note:
        lines += [note, ""]
    lines += ["````text", f"$ {cmd}", out, f"(종료 코드 {code})", "````", ""]
    return lines


def main() -> int:
    if not KEY:
        print("AI_API_KEY 환경변수가 없습니다. 키를 설정한 뒤 실행하세요.", file=sys.stderr)
        return 4
    repo = make_repo()
    md = ["# 실행 기록 (실제 AI API 호출)", "",
          f"- 생성: {datetime.now():%Y-%m-%d %H:%M:%S} · Python {platform.python_version()} · {platform.system()} {platform.release()}",
          "- `python scripts/demo.py` 가 예제 저장소(wordcount)를 만들고 아래 명령을 차례로 실행해, 터미널 출력을 그대로 옮겼다.",
          "- API 키는 환경변수 `AI_API_KEY` 로만 전달했고 출력에는 나오지 않는다.", ""]
    calls = 0

    def pause() -> None:
        time.sleep(PAUSE)

    try:
        md.append("## 1. 기본 흐름")
        md.append("")
        out, code = run(repo, ["commit"])
        md += block("변경 사항이 없을 때", "python main.py commit", out, code)
        (repo / "wordcount.py").write_text(CHANGED_CODE, encoding="utf-8")
        (repo / "test_wordcount.py").write_text(TEST_CODE, encoding="utf-8")
        out, code = run(repo, ["commit"], drop_key=True)
        md += block("API 키 환경변수가 없을 때", "python main.py commit   # AI_API_KEY 미설정", out, code)
        git(repo, "add", ".")
        out, code = run(repo, ["commit", "--why", "구두점이 붙은 단어를 따로 세는 버그가 있었고, 자주 나온 단어도 보고 싶었다"])
        calls += 1
        md += block("커밋 메시지 생성 (스테이징된 변경)", 'python main.py commit --why "구두점이 붙은 단어를 따로 세는 버그가 있었고, 자주 나온 단어도 보고 싶었다"', out, code)
        git(repo, "commit", "-q", "-m", "feat: 단어 세기 정규식 + top_words")
        pause()

        git(repo, "checkout", "-q", "-b", "feature/top-words-limit")
        (repo / "wordcount.py").write_text(CHANGED_CODE.replace("def main() -> None:\n    import sys\n    text = sys.stdin.read()",
                                                               "def main() -> None:\n    import sys\n    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3\n    text = sys.stdin.read()")
                                           .replace("in top_words(text):", "in top_words(text, n):"), encoding="utf-8")
        (repo / "README.md").write_text("# wordcount\n\n표준 입력의 단어 수와 자주 나온 단어를 센다.\n\n```bash\necho \"a b a\" | python wordcount.py 5   # 상위 5개\n```\n", encoding="utf-8")
        git(repo, "add", ".")
        git(repo, "commit", "-q", "-m", "feat: 상위 단어 개수를 인자로 받기")
        out, code = run(repo, ["pr", "--base", "main"])
        calls += 1
        md += block("PR 제목/본문 생성 (feature 브랜치 → main)", "python main.py pr --base main", out, code)
        pause()

        md += ["## 2. 파라미터에 따른 차이 (같은 변경, 같은 프롬프트)", ""]
        git(repo, "checkout", "-q", "main")
        (repo / "wordcount.py").write_text(CHANGED_CODE.replace('"""가장 많이 나온 단어 n개 (대소문자 무시)."""', '"""가장 많이 나온 단어 n개 (대소문자 무시, 한 글자 단어 제외)."""')
                                           .replace("for word in WORD_RE.findall(text.lower()):", "for word in WORD_RE.findall(text.lower()):\n        if len(word) < 2:\n            continue"), encoding="utf-8")
        for t in ("0.0", "1.5"):
            out, code = run(repo, ["commit", "-temperature", t, "--no-retry"])
            calls += 1
            md += block(f"temperature {t}", f"python main.py commit -temperature {t} --no-retry", out, code)
            pause()
        out, code = run(repo, ["commit", "-max-tokens", "64", "--no-retry"])
        calls += 1
        md += block("max_tokens 를 너무 작게 (64)", "python main.py commit -max-tokens 64 --no-retry", out, code,
                    "출력 토큰 상한이 작으면 JSON 이 중간에 잘린다 → 오류 원인과 해결 힌트를 출력한다.")
        pause()
        out, code = run(repo, ["commit", "-model", "gemini-no-such-model"])
        calls += 1
        md += block("없는 모델 이름", "python main.py commit -model gemini-no-such-model", out, code)
        pause()

        md += ["## 3. 안전 모드 ON / OFF (보너스: 안전 모드 고도화)", "",
               "가짜 비밀값이 들어간 파일을 추가하고, AI 를 부르지 않는 `--dry-run --show-prompt` 로 **실제로 보내질 내용**을 비교한다.", ""]
        (repo / "settings.py").write_text(SECRET_CHANGE, encoding="utf-8")
        (repo / ".env").write_text("GEMINI_API_KEY=AIzaSyFAKE11111111111111111111111111111\n", encoding="utf-8")
        git(repo, "add", "settings.py", ".env")
        out, code = run(repo, ["commit", "--dry-run", "--show-prompt"])
        md += block("안전 모드 ON (기본값)", "python main.py commit --dry-run --show-prompt", out, code)
        out, code = run(repo, ["commit", "--dry-run", "--show-prompt", "--no-safe-mode"])
        md += block("안전 모드 OFF", "python main.py commit --dry-run --show-prompt --no-safe-mode", out, code)
        git(repo, "reset", "-q")
        (repo / "settings.py").unlink()
        (repo / ".env").unlink()

        md += ["## 4. 컨벤션 적용 전/후 (보너스: 커밋/PR 템플릿 커스터마이징)", ""]
        git(repo, "add", ".")
        out, code = run(repo, ["commit", "--no-convention"])
        calls += 1
        md += block("적용 전: 기본 규칙 (Conventional Commits)", "python main.py commit --no-convention", out, code)
        pause()
        shutil.copy(ROOT / "conventions" / "codyssey.json", repo / ".ai-gitgen.json")
        out, code = run(repo, ["commit"])
        calls += 1
        md += block("적용 후: 코디세이 저장소 컨벤션 (.ai-gitgen.json)", "python main.py commit   # 루트의 .ai-gitgen.json 자동 적용", out, code)
    finally:
        shutil.rmtree(repo.parent, ignore_errors=True)

    md.insert(5, f"- 이번 실행의 AI API 호출 수: 약 {calls}회 (dry-run 과 오류 사례는 호출 0회)")
    md.insert(6, "")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(md).rstrip() + "\n", encoding="utf-8")
    print(f"   {OUT.relative_to(ROOT)} 작성 (AI 호출 약 {calls}회)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
