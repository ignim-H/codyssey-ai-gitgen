"""기본값과 컨벤션 설정 파일(.ai-gitgen.json) 읽기."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from gitgen.errors import UsageError

CONFIG_FILE = ".ai-gitgen.json"
DEFAULT_MODEL = "gemini-3.5-flash-lite"  # 2026-12: gemini-2.5-flash 는 신규 사용자에게 404 (no longer available to new users)
DEFAULT_TEMPERATURE = 0.3
DEFAULT_MAX_TOKENS = {"commit": 1024, "pr": 2048}
API_KEY_ENV = ("AI_API_KEY", "GEMINI_API_KEY")   # 앞의 것을 먼저 본다


@dataclass(slots=True)
class Convention:
    """커밋/PR 작성 규칙. 설정 파일이 없으면 Conventional Commits(소문자 type) 기본값."""

    name: str = "기본 (Conventional Commits)"
    commit_types: list[str] = field(default_factory=lambda: ["feat", "fix", "docs", "refactor", "style", "test", "chore", "perf", "build", "ci"])
    commit_format: str = "<type>: <요약>"
    use_scope: bool = False
    title_recommended: int = 50
    title_max: int = 72
    body_bullets: tuple[int, int] = (1, 4)
    pr_title_max: int = 80
    pr_sections: list[str] = field(default_factory=lambda: ["Why", "What", "How to Test"])
    pr_extra_sections: list[str] = field(default_factory=list)
    language: str = "ko"
    tone: str = "간결한 서술형. 추측하지 말고 diff 에 있는 사실만 쓴다."
    examples: list[str] = field(default_factory=list)
    source: str = "내장 기본값"


def load_convention(root: Path, path: str | None, disabled: bool) -> tuple[Convention, dict[str, Any]]:
    """(컨벤션, safe_mode 설정) 을 돌려준다. path 가 없으면 프로젝트 루트의 .ai-gitgen.json 을 찾는다."""
    conv = Convention()
    if disabled:
        return conv, {}
    file = Path(path) if path else root / CONFIG_FILE
    if not file.exists():
        if path:
            raise UsageError(f"컨벤션 파일이 없습니다: {path}", "경로를 확인하거나 --convention 을 빼고 실행하세요.")
        return conv, {}
    try:
        data = json.loads(file.read_text(encoding="utf-8-sig"))
    except ValueError as e:
        raise UsageError(f"{file.name} 이(가) 올바른 JSON 이 아닙니다: {e}", "쉼표·따옴표를 확인하세요.") from None
    c = data.get("commit", {})
    p = data.get("pr", {})
    conv = Convention(
        name=data.get("name", file.name),
        commit_types=c.get("types", conv.commit_types),
        commit_format=c.get("format", conv.commit_format),
        use_scope=bool(c.get("scope", conv.use_scope)),
        title_recommended=int(c.get("title_recommended", conv.title_recommended)),
        title_max=min(int(c.get("title_max", conv.title_max)), 72),
        body_bullets=(int(c.get("body_bullets", conv.body_bullets)[0]), int(c.get("body_bullets", conv.body_bullets)[1])),
        pr_title_max=min(int(p.get("title_max", conv.pr_title_max)), 80),
        pr_sections=["Why", "What", "How to Test"],          # 과제 필수 섹션은 바꿀 수 없음
        pr_extra_sections=p.get("extra_sections", []),
        language=data.get("language", conv.language),
        tone=data.get("tone", conv.tone),
        examples=c.get("examples", []),
        source=str(file),
    )
    return conv, data.get("safe_mode", {})
