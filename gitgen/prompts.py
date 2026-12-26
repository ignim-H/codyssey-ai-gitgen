"""프롬프트 설계. 역할(system) 과 입력(user) 을 나누고, 출력은 JSON 으로 받아 형식을 코드에서 검증한다.

설계 원칙
  1. 규칙은 숫자로: "짧게" 가 아니라 "제목 50자 이내(최대 72자)"
  2. 근거를 제한: diff 에 없는 내용(테스트 결과, 이슈 번호 등)을 지어내지 않게 명시
  3. 맥락을 함께: 브랜치 이름, 변경 파일 목록(git status), 변경 통계(git diff --stat), 사용자가 준 변경 이유(--why)
  4. 형식은 JSON 스키마로 강제 → 섹션 누락을 코드가 바로 잡아낼 수 있음
"""

from __future__ import annotations

from gitgen.config import Convention
from gitgen.gitinfo import ChangeSet

LANG_NAMES = {"ko": "한국어", "en": "English"}

COMMIT_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "summary": {"type": "ARRAY", "items": {"type": "STRING"}, "description": "변경 요약 1~3줄"},
        "title": {"type": "STRING", "description": "커밋 제목 1줄"},
        "body": {"type": "ARRAY", "items": {"type": "STRING"}, "description": "커밋 본문 불릿 (앞의 '- ' 는 빼고)"},
    },
    "required": ["summary", "title", "body"],
}

PR_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "summary": {"type": "ARRAY", "items": {"type": "STRING"}},
        "title": {"type": "STRING"},
        "why": {"type": "ARRAY", "items": {"type": "STRING"}},
        "what": {"type": "ARRAY", "items": {"type": "STRING"}},
        "how_to_test": {"type": "ARRAY", "items": {"type": "STRING"}},
        "extra": {"type": "ARRAY", "items": {"type": "STRING"}, "description": "추가 섹션 내용 (컨벤션에 있을 때만)"},
    },
    "required": ["summary", "title", "why", "what", "how_to_test"],
}


def system_prompt(kind: str, conv: Convention) -> str:
    lang = LANG_NAMES.get(conv.language, conv.language)
    common = [
        "너는 코드 리뷰 경험이 많은 시니어 개발자다. 주어진 git 변경 사항만 근거로 글을 쓴다.",
        f"- 언어: {lang}. 코드 식별자(함수·파일 이름)는 원문 그대로 쓴다.",
        f"- 문체: {conv.tone}",
        "- diff 에 없는 내용(테스트를 실제로 돌렸다는 말, 이슈 번호, 성능 수치 등)은 지어내지 않는다.",
        "- [MASKED:...] 로 가려진 값은 추측하거나 복원하지 않는다.",
        "- 반드시 지정한 JSON 형식으로만 답한다.",
    ]
    if kind == "commit":
        types = ", ".join(conv.commit_types)
        rules = [
            "작업: 커밋 메시지를 만든다.",
            f"- title: 형식 '{conv.commit_format}'. type 은 다음 중 하나: {types}." + (" scope 는 괄호로 표기할 수 있다: type(scope): 요약" if conv.use_scope else ""),
            f"- title 길이: {conv.title_recommended}자 이내를 목표로 하고 절대 {conv.title_max}자를 넘기지 않는다. 마침표로 끝내지 않는다.",
            f"- body: 핵심 변경을 {conv.body_bullets[0]}~{conv.body_bullets[1]}개 불릿으로. 변경된 파일(또는 모듈) 이름을 1~3개 언급한다. 각 불릿은 한 줄.",
            "- summary: 이번 변경을 1~3줄로 요약 (사람이 먼저 읽는 설명).",
        ]
        if conv.examples:
            rules.append("- 이 팀의 실제 커밋 예시 (형식과 말투를 따른다):\n" + "\n".join(f"    {e}" for e in conv.examples))
    else:
        rules = [
            "작업: Pull Request 제목과 본문 초안을 만든다.",
            f"- title: 1줄, {conv.pr_title_max}자 이내. 커밋 제목과 같은 형식('{conv.commit_format}', type: {', '.join(conv.commit_types)}).",
            "- why: 변경 배경·필요성 1~3개. 사용자가 준 '변경 이유' 가 있으면 그것을 우선 근거로 쓴다.",
            "- what: 핵심 변경 사항 2~5개. 파일/모듈 이름을 포함한다.",
            "- how_to_test: 리뷰어가 따라 할 수 있는 확인 방법 1~4개 (명령어는 백틱으로). 실제로 실행했다고 단정하지 않는다.",
            "- summary: 변경 요약 1~3줄.",
        ]
        if conv.pr_extra_sections:
            rules.append(f"- extra: 다음 추가 섹션에 넣을 불릿을 순서대로: {', '.join(conv.pr_extra_sections)}")
    return "\n".join(rules + [""] + common)


def user_prompt(cs: ChangeSet, safe_diff: str, why: str | None) -> str:
    files = "\n".join(f"- {f.path} ({f.label})" for f in cs.files[:50]) or "- (없음)"
    parts = [
        f"## 브랜치\n{cs.branch}",
        f"## 변경 범위\n{cs.source}",
        f"## 변경된 파일 (git status)\n{files}",
        f"## 변경 통계 (git diff --stat)\n{cs.stat.rstrip() or '(없음)'}",
    ]
    if why:
        parts.append(f"## 변경 이유 (작성자가 직접 적은 것)\n{why}")
    parts.append(f"## diff\n```diff\n{safe_diff.rstrip()}\n```")
    return "\n\n".join(parts)


def retry_prompt(problems: list[str]) -> str:
    return "이전 답변이 아래 규칙을 어겼다. 규칙을 지켜 JSON 전체를 다시 만들어라.\n" + "\n".join(f"- {p}" for p in problems)
