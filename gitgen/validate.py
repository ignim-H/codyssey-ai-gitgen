"""생성된 텍스트가 실무 규칙(길이·템플릿·표현)을 지키는지 검사하고, 끝내 못 지키면 다듬는다."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from gitgen.config import Convention


@dataclass(slots=True)
class Draft:
    kind: str
    summary: list[str]
    title: str
    body: list[str] = field(default_factory=list)            # commit
    sections: dict[str, list[str]] = field(default_factory=dict)   # pr: Why/What/How to Test (+extra)
    notes: list[str] = field(default_factory=list)            # 다듬은 내용 (사용자에게 알림)


def parse_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z]*\n|\n?```$", "", cleaned)
    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise ValueError("JSON 객체가 아닙니다")
    return data


def _clean_list(items: object) -> list[str]:
    if not isinstance(items, list):
        return []
    out = []
    for item in items:
        line = " ".join(str(item).split())
        line = re.sub(r"^[-*•]\s*", "", line)
        if line:
            out.append(line)
    return out


def to_draft(kind: str, data: dict[str, Any], conv: Convention) -> Draft:
    title = " ".join(str(data.get("title", "")).split()).rstrip(".")
    title = re.sub(r"^#+\s*", "", title)
    if kind == "commit":
        return Draft(kind, _clean_list(data.get("summary")), title, body=_clean_list(data.get("body")))
    sections = {"Why": _clean_list(data.get("why")), "What": _clean_list(data.get("what")), "How to Test": _clean_list(data.get("how_to_test"))}
    extra = _clean_list(data.get("extra"))
    if conv.pr_extra_sections:
        sections[conv.pr_extra_sections[0]] = extra
    return Draft(kind, _clean_list(data.get("summary")), title, sections=sections)


def title_pattern(conv: Convention) -> re.Pattern[str]:
    types = "|".join(re.escape(t) for t in conv.commit_types)
    scope = r"(\([^)]+\))?" if conv.use_scope else ""
    return re.compile(rf"^({types}){scope}!?: \S")


def problems(d: Draft, conv: Convention) -> tuple[list[str], list[str]]:
    """(반드시 고쳐야 할 문제, 권장 위반 경고)"""
    errors: list[str] = []
    warns: list[str] = []
    if not d.title:
        errors.append("제목이 비어 있음")
    if d.kind == "commit":
        if len(d.title) > conv.title_max:
            errors.append(f"커밋 제목 {len(d.title)}자 → 최대 {conv.title_max}자")
        elif len(d.title) > conv.title_recommended:
            warns.append(f"커밋 제목 {len(d.title)}자 (권장 {conv.title_recommended}자 이내)")
        if d.title and not title_pattern(conv).match(d.title):
            errors.append(f"커밋 제목이 '{conv.commit_format}' 형식(type: {', '.join(conv.commit_types)})이 아님")
        lo, hi = conv.body_bullets
        if not lo <= len(d.body) <= hi:
            errors.append(f"본문 불릿 {len(d.body)}개 → {lo}~{hi}개")
    else:
        if len(d.title) > conv.pr_title_max:
            errors.append(f"PR 제목 {len(d.title)}자 → 최대 {conv.pr_title_max}자")
        for name in conv.pr_sections + conv.pr_extra_sections[:1]:   # 컨벤션의 추가 섹션(예: Checklist)도 비면 안 됨
            if not d.sections.get(name):
                errors.append(f"PR 본문 '{name}' 섹션에 불릿이 없음")
    if not d.summary:
        warns.append("변경 요약이 비어 있음")
    return errors, warns


def cut(text: str, limit: int) -> str:
    """limit 자 안에서 단어가 잘리지 않게 자른다."""
    if len(text) <= limit:
        return text
    head = text[: limit - 1]
    space = head.rfind(" ")
    return (head[:space] if space > limit // 2 else head).rstrip(" ,.:;") + "…"


def polish(d: Draft, conv: Convention) -> Draft:
    """재생성 후에도 남은 문제를 후처리로 맞춘다. 무엇을 고쳤는지 notes 에 남긴다."""
    if d.kind == "commit":
        if len(d.title) > conv.title_max:
            d.notes.append(f"제목을 {conv.title_max}자로 줄였습니다 (원래 {len(d.title)}자)")
            d.title = cut(d.title, conv.title_max)
        if d.title and not title_pattern(conv).match(d.title):
            prefix = "chore" if "chore" in conv.commit_types else conv.commit_types[-1]
            d.notes.append(f"제목이 형식에 맞지 않아 앞에 '{prefix}:' 를 붙였습니다 — type 이 맞는지 검토하세요")
            d.title = cut(f"{prefix}: {d.title}", conv.title_max)
        lo, hi = conv.body_bullets
        if len(d.body) > hi:
            d.notes.append(f"본문 불릿을 {hi}개로 줄였습니다 (원래 {len(d.body)}개)")
            d.body = d.body[:hi]
        if len(d.body) < lo:
            d.notes.append("본문 불릿이 없어 검토 필요 표시를 넣었습니다")
            d.body = ["(검토 필요: 핵심 변경 사항을 직접 적어 주세요)"]
    else:
        if len(d.title) > conv.pr_title_max:
            d.notes.append(f"PR 제목을 {conv.pr_title_max}자로 줄였습니다 (원래 {len(d.title)}자)")
            d.title = cut(d.title, conv.pr_title_max)
        for name in conv.pr_sections + conv.pr_extra_sections[:1]:
            if not d.sections.get(name):
                d.notes.append(f"'{name}' 섹션이 비어 검토 필요 표시를 넣었습니다")
                d.sections[name] = ["(검토 필요: 직접 채워 주세요)"]
    return d
