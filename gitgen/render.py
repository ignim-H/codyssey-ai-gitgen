"""터미널 출력: 사용자가 검토하기 쉽게 구분선으로 구획을 나눈다."""

from __future__ import annotations

from gitgen.config import Convention
from gitgen.validate import Draft

LINE = "-" * 60


def commit_text(d: Draft) -> str:
    """git commit -F 에 그대로 넣을 수 있는 텍스트 (제목, 빈 줄, 불릿 본문)."""
    body = "\n".join(f"- {b}" for b in d.body)
    return f"{d.title}\n\n{body}\n" if body else f"{d.title}\n"


def pr_body(d: Draft) -> str:
    blocks = []
    for name, items in d.sections.items():
        blocks.append(f"## {name}\n" + "\n".join(f"- {i}" for i in items))
    return "\n\n".join(blocks) + "\n"


def checks(d: Draft, conv: Convention) -> list[str]:
    out = []
    if d.kind == "commit":
        mark = "✓" if len(d.title) <= conv.title_recommended else ("△ 권장 초과" if len(d.title) <= conv.title_max else "✗")
        out.append(f"제목 {len(d.title)}자 (권장 {conv.title_recommended} / 최대 {conv.title_max}) {mark}")
        out.append(f"본문 불릿 {len(d.body)}개 ({conv.body_bullets[0]}~{conv.body_bullets[1]}) {'✓' if conv.body_bullets[0] <= len(d.body) <= conv.body_bullets[1] else '✗'}")
    else:
        out.append(f"PR 제목 {len(d.title)}자 (최대 {conv.pr_title_max}) {'✓' if len(d.title) <= conv.pr_title_max else '✗'}")
        for name in conv.pr_sections:
            n = len(d.sections.get(name, []))
            out.append(f"## {name} 불릿 {n}개 {'✓' if n >= 1 else '✗'}")
    return out


def render(d: Draft, conv: Convention) -> str:
    parts = ["", "=" * 60, " 변경 요약", "=" * 60]
    parts += [f"- {s}" for s in d.summary] or ["- (요약 없음)"]
    if d.kind == "commit":
        parts += ["", "--- Commit Message " + "-" * 41, commit_text(d).rstrip("\n"), LINE]
    else:
        parts += ["", "--- PR Title " + "-" * 47, d.title, "", "--- PR Body " + "-" * 48, pr_body(d).rstrip("\n"), LINE]
    parts += ["", "[검증] " + " / ".join(checks(d, conv))]
    for note in d.notes:
        parts.append(f"[다듬음] {note}")
    return "\n".join(parts)
