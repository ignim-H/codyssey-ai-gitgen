"""안전 모드: diff 를 AI 로 보내기 전에 민감정보를 가리고(마스킹), 보낼 양을 제한한다.

정책 (기본값, 설정 파일 .ai-gitgen.json 의 "safe_mode" 나 CLI 옵션으로 바꿀 수 있음)
  1. 민감 파일은 내용 전체 제외: .env*, *.pem, *.key, id_rsa*, *.p12, *.pfx, credentials*, *secret*
  2. 정규식 마스킹: API 키(Google/AWS/OpenAI/GitHub/Slack), JWT, 개인키 블록,
     'password=…' 같은 대입문, 이메일, 휴대폰 번호, 주민등록번호
  3. 전송 한도: 최대 10개 파일, 최대 200줄 (넘으면 잘라내고 몇 줄을 뺐는지 알려 줌)
"""

from __future__ import annotations

import fnmatch
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

DEFAULT_PATTERNS: dict[str, str] = {
    "private_key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)",
    "google_api_key": r"AIza[0-9A-Za-z_\-]{30,}",
    "aws_access_key": r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b",
    "openai_key": r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{20,}",
    "github_token": r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})",
    "slack_token": r"\bxox[abprs]-[A-Za-z0-9\-]{10,}",
    "jwt": r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}",
    "secret_assignment": r"(?i)\b([A-Za-z0-9_]*(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key)[A-Za-z0-9_]*)(\s*[:=]\s*)(['\"]?)(?!\[MASKED)([^\s'\"]{4,})\3",
    "email": r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b",
    "phone_kr": r"\b01[016789][- .]?\d{3,4}[- .]?\d{4}\b",
    "rrn_kr": r"\b\d{6}-[1-4]\d{6}\b",
}

DEFAULT_EXCLUDE = [".env", ".env.*", "*.pem", "*.key", "id_rsa*", "id_ed25519*", "*.p12", "*.pfx", "credentials*", "*secret*"]


@dataclass(slots=True)
class SafePolicy:
    enabled: bool = True
    max_files: int = 10
    max_lines: int = 200
    patterns: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_PATTERNS))
    exclude_globs: list[str] = field(default_factory=lambda: list(DEFAULT_EXCLUDE))

    @classmethod
    def from_config(cls, cfg: dict[str, Any], enabled: bool = True) -> "SafePolicy":
        policy = cls(enabled=enabled)
        policy.max_files = int(cfg.get("max_files", policy.max_files))
        policy.max_lines = int(cfg.get("max_lines", policy.max_lines))
        policy.patterns.update(cfg.get("extra_patterns", {}))
        for name in cfg.get("disable_patterns", []):
            policy.patterns.pop(name, None)
        policy.exclude_globs += cfg.get("extra_exclude", [])
        for name, pattern in policy.patterns.items():   # 설정 파일의 정규식이 틀리면 바로 알려 준다
            try:
                re.compile(pattern)
            except re.error as e:
                from gitgen.errors import UsageError
                raise UsageError(f"safe_mode 정규식 '{name}' 이(가) 올바르지 않습니다: {e}", ".ai-gitgen.json 의 extra_patterns 를 확인하세요.") from None
        return policy


@dataclass(slots=True)
class SafeReport:
    masked: Counter[str] = field(default_factory=Counter)
    excluded_files: list[str] = field(default_factory=list)
    dropped_files: list[str] = field(default_factory=list)
    lines_before: int = 0
    lines_after: int = 0

    def summary(self) -> str:
        parts = []
        parts.append(f"마스킹 {sum(self.masked.values())}건" + (f" ({', '.join(f'{k} {v}' for k, v in sorted(self.masked.items()))})" if self.masked else ""))
        parts.append(f"민감 파일 제외 {len(self.excluded_files)}개" + (f" ({', '.join(self.excluded_files)})" if self.excluded_files else ""))
        if self.dropped_files:
            parts.append(f"파일 한도로 뺀 파일 {len(self.dropped_files)}개")
        parts.append(f"diff {self.lines_before}줄 → {self.lines_after}줄 전송")
        return ", ".join(parts)


def split_files(diff: str) -> list[tuple[str, str]]:
    """diff 텍스트를 파일 단위로 나눈다 → [(경로, 그 파일의 diff), ...]"""
    chunks: list[tuple[str, str]] = []
    current: list[str] = []
    path = ""
    for line in diff.splitlines(keepends=True):
        if line.startswith("diff --git "):
            if current:
                chunks.append((path, "".join(current)))
            current = [line]
            path = line.rstrip("\n").split(" b/", 1)[-1] if " b/" in line else line.split()[-1]
        else:
            current.append(line)
    if current:
        chunks.append((path, "".join(current)))
    return chunks


def is_sensitive_file(path: str, globs: list[str]) -> bool:
    name = path.replace("\\", "/").rsplit("/", 1)[-1]
    return any(fnmatch.fnmatch(name, g) or fnmatch.fnmatch(path, g) for g in globs)


def mask_text(text: str, patterns: dict[str, str], counter: Counter[str]) -> str:
    for name, pattern in patterns.items():
        regex = re.compile(pattern)

        def repl(m: re.Match[str], name: str = name) -> str:
            counter[name] += 1
            if name == "secret_assignment":       # 변수 이름은 남기고 값만 가린다 → AI 가 '무엇을 바꿨는지' 는 알 수 있게
                return f"{m.group(1)}{m.group(2)}{m.group(3)}[MASKED]{m.group(3)}"
            return f"[MASKED:{name}]"

        text = regex.sub(repl, text)
    return text


def apply(diff: str, policy: SafePolicy) -> tuple[str, SafeReport]:
    report = SafeReport(lines_before=len(diff.splitlines()))
    if not policy.enabled:
        report.lines_after = report.lines_before
        return diff, report
    kept: list[str] = []
    for index, (path, chunk) in enumerate(split_files(diff)):
        if is_sensitive_file(path, policy.exclude_globs):
            report.excluded_files.append(path)
            kept.append(f"diff --git a/{path} b/{path}\n(민감할 수 있는 파일이라 내용은 보내지 않음)\n")
            continue
        if len([k for k in kept if k.startswith("diff --git")]) >= policy.max_files:
            report.dropped_files.append(path)
            continue
        kept.append(mask_text(chunk, policy.patterns, report.masked))
    lines = "".join(kept).splitlines()
    if len(lines) > policy.max_lines:
        cut = len(lines) - policy.max_lines
        lines = lines[: policy.max_lines] + [f"... (전송 한도 {policy.max_lines}줄을 넘어 {cut}줄 생략)"]
    if report.dropped_files:
        lines.append(f"... (파일 한도 {policy.max_files}개를 넘어 {len(report.dropped_files)}개 파일 생략: {', '.join(report.dropped_files)})")
    report.lines_after = len(lines)
    return "\n".join(lines) + ("\n" if lines else ""), report
