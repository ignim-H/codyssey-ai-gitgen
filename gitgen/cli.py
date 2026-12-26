"""CLI: python main.py commit | pr [옵션]

한 번 실행하면 Git 수집 → 안전 처리 → AI 호출(1회, 형식 위반 시 최대 1회 재생성) → 검증·다듬기 → 출력까지 끝까지 진행한다.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from gitgen import __version__, gitinfo, prompts, safety
from gitgen.config import DEFAULT_MAX_TOKENS, DEFAULT_MODEL, DEFAULT_TEMPERATURE, load_convention
from gitgen.errors import ApiError, ExitCode, GitGenError, UsageError
from gitgen.llm import GeminiClient, read_api_key
from gitgen.render import commit_text, pr_body, render
from gitgen.validate import parse_json, polish, problems, to_draft

EPILOG = """
예시:
  python main.py commit                         스테이징된 변경(없으면 작업 폴더 변경)으로 커밋 메시지
  python main.py commit --why "로그인 실패 시 원인을 보여 주려고"   변경 이유를 맥락으로 추가
  python main.py pr --base main                 main 에서 갈라진 뒤의 변경으로 PR 제목/본문
  python main.py commit --dry-run --show-prompt AI 를 부르지 않고 보낼 내용만 확인 (키 불필요)
  python main.py commit -temperature 0.1 -max-tokens 800 -model gemini-3.5-flash-lite

API 키: 환경변수 AI_API_KEY (없으면 GEMINI_API_KEY). 코드·저장소에 넣지 마세요.
종료 코드: 0 성공 / 1 일반 오류 / 2 사용법 / 3 Git 저장소 아님 / 4 API 키 없음 / 5 AI API 호출 실패
"""


def info(msg: str) -> None:
    print(f"[INFO] {msg}", flush=True)


def opt(p: argparse.ArgumentParser, name: str, **kw: object) -> None:
    """--max-tokens 와 -max-tokens 를 같은 옵션으로 받는다 (과제 표기 + 리눅스 표준 표기)."""
    p.add_argument(f"--{name}", f"-{name}", **kw)  # type: ignore[arg-type]


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        self.print_usage(sys.stderr)
        print(f"[ERROR] 옵션 사용법이 올바르지 않습니다: {message}", file=sys.stderr)
        print("[HINT] python main.py --help 로 사용법을 확인하세요.", file=sys.stderr)
        raise SystemExit(ExitCode.USAGE)


def build_parser() -> argparse.ArgumentParser:
    parser = Parser(prog="python main.py", description=f"ai-gitgen {__version__} - git 변경 사항으로 커밋 메시지·PR 초안 만들기",
                    epilog=EPILOG.strip("\n"), formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    parser.add_argument("-V", "--version", action="version", version=f"ai-gitgen {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="<commit|pr>", parser_class=Parser)
    for name, help_text in (("commit", "커밋 메시지 생성"), ("pr", "PR 제목/본문 초안 생성")):
        p = sub.add_parser(name, help=help_text, description=help_text, allow_abbrev=False)
        opt(p, "model", default=os.environ.get("AI_MODEL", DEFAULT_MODEL), metavar="NAME", help=f"모델 (기본 {DEFAULT_MODEL}, 환경변수 AI_MODEL 로도 지정)")
        opt(p, "temperature", type=float, default=DEFAULT_TEMPERATURE, metavar="T", help=f"0~2, 낮을수록 일관됨 (기본 {DEFAULT_TEMPERATURE})")
        opt(p, "max-tokens", dest="max_tokens", type=int, default=DEFAULT_MAX_TOKENS[name], metavar="N", help=f"출력 토큰 상한 (기본 {DEFAULT_MAX_TOKENS[name]})")
        opt(p, "why", metavar="TEXT", help="변경 이유 (AI 가 Why/본문의 근거로 씀)")
        opt(p, "lang", choices=["ko", "en"], help="결과 언어 (기본: 컨벤션 설정, 없으면 ko)")
        opt(p, "convention", metavar="PATH", help="컨벤션 설정 파일 (기본: 루트의 .ai-gitgen.json 이 있으면 사용)")
        opt(p, "no-convention", dest="no_convention", action="store_true", help="컨벤션 파일을 무시하고 기본 규칙 사용")
        opt(p, "safe-mode", dest="safe_mode", action="store_true", default=True, help="민감정보 마스킹 + 전송 한도 (기본 켜짐)")
        opt(p, "no-safe-mode", dest="safe_mode", action="store_false", help="안전 모드 끄기 (비교용, 권장하지 않음)")
        opt(p, "max-files", dest="max_files", type=int, metavar="N", help="안전 모드: 보낼 최대 파일 수 (기본 10)")
        opt(p, "max-lines", dest="max_lines", type=int, metavar="N", help="안전 모드: 보낼 최대 diff 줄 수 (기본 200)")
        opt(p, "max-calls", dest="max_calls", type=int, default=2, metavar="N", help="1회 실행 최대 API 호출 수 (기본 2 = 생성 1 + 형식 위반 시 재생성 1)")
        opt(p, "no-retry", dest="no_retry", action="store_true", help="형식 위반이어도 재생성하지 않고 후처리만 (호출 1회 고정)")
        opt(p, "timeout", type=float, default=60.0, metavar="SEC", help="API 응답 대기 시간 (기본 60초)")
        opt(p, "dry-run", dest="dry_run", action="store_true", help="AI 를 부르지 않고 수집·안전 처리 결과만 출력")
        opt(p, "show-prompt", dest="show_prompt", action="store_true", help="AI 에 보내는 프롬프트 전체를 출력")
        opt(p, "save", metavar="PATH", help="결과를 파일로 저장 (commit: git commit -F PATH 로 바로 사용)")
        if name == "commit":
            opt(p, "include-untracked", dest="include_untracked", action="store_true", help="추적하지 않는 새 파일의 내용도 포함")
        else:
            opt(p, "base", default="main", metavar="BRANCH", help="비교할 기준 브랜치 (기본 main)")
        p.set_defaults(func=run)
    return parser


def validate_args(args: argparse.Namespace) -> None:
    if not 0.0 <= args.temperature <= 2.0:
        raise UsageError(f"--temperature 는 0~2 사이여야 합니다: {args.temperature}", "예: --temperature 0.3")
    if not 64 <= args.max_tokens <= 8192:
        raise UsageError(f"--max-tokens 는 64~8192 사이여야 합니다: {args.max_tokens}", "예: --max-tokens 1024")
    for name in ("max_files", "max_lines", "max_calls"):
        value = getattr(args, name)
        if value is not None and value < 1:
            raise UsageError(f"--{name.replace('_', '-')} 는 1 이상이어야 합니다: {value}")


def run(args: argparse.Namespace) -> int:
    validate_args(args)
    root = Path.cwd()
    gitinfo.ensure_repo_root(root)
    conv, safe_cfg = load_convention(root, args.convention, args.no_convention)
    if args.lang:
        conv.language = args.lang
    policy = safety.SafePolicy.from_config(safe_cfg, enabled=args.safe_mode)
    if args.max_files:
        policy.max_files = args.max_files
    if args.max_lines:
        policy.max_lines = args.max_lines

    # 1) Git 수집
    if args.command == "commit":
        cs = gitinfo.collect_for_commit(root, include_untracked=args.include_untracked)
    else:
        cs = gitinfo.collect_for_pr(root, args.base)
        info(f"현재 브랜치: {cs.branch} (기준: {args.base})")
    if cs.is_empty:
        what = "커밋 메시지" if args.command == "commit" else "PR 초안"
        info(f"변경 사항이 없습니다. {what}를 생성하지 않고 종료합니다.")
        return 0
    info(f"Git status 수집 완료: {len(cs.files)}개 파일 변경 감지 ({cs.source})")
    info(f"Git diff 수집 완료: {cs.diff_lines}줄")
    for note in cs.notes:
        info(note)

    # 2) 안전 처리
    safe_diff, report = safety.apply(cs.diff, policy)
    if policy.enabled:
        print(f"[SAFE] 안전 모드 ON: {report.summary()}")
    else:
        print(f"[SAFE] 안전 모드 OFF: diff {report.lines_before}줄을 가공 없이 전송합니다. 민감정보가 없는지 직접 확인하세요.")
    why = safety.mask_text(args.why, policy.patterns, report.masked) if (args.why and policy.enabled) else args.why

    # 3) 프롬프트
    system = prompts.system_prompt(args.command, conv)
    user = prompts.user_prompt(cs, safe_diff, why)
    schema = prompts.COMMIT_SCHEMA if args.command == "commit" else prompts.PR_SCHEMA
    info(f"컨벤션: {conv.name} [{conv.source}]")
    if args.show_prompt or args.dry_run:
        print("\n" + "=" * 60 + "\n [system]\n" + "=" * 60 + f"\n{system}\n" + "=" * 60 + "\n [user]\n" + "=" * 60 + f"\n{user}\n")
    if args.dry_run:
        info("--dry-run: AI API 를 호출하지 않고 종료합니다 (호출 0회).")
        return 0

    # 4) AI 호출 (+ 형식 위반이면 1회 재생성)
    read_api_key()   # 키가 없으면 요청을 만들기 전에 멈춘다
    client = GeminiClient(args.model, args.temperature, args.max_tokens, timeout=args.timeout, max_calls=1 if args.no_retry else args.max_calls)
    info(f"AI API 요청 중... (model={args.model}, temperature={args.temperature}, max_tokens={args.max_tokens})")
    messages = [("user", user)]
    draft = None
    errors: list[str] = []
    while True:
        result = client.generate(system, messages, schema)
        try:
            draft = to_draft(args.command, parse_json(result.text), conv)
            errors, warns = problems(draft, conv)
        except ValueError as e:
            if result.finish_reason == "MAX_TOKENS":
                raise ApiError(f"출력 토큰 한도(max_tokens={args.max_tokens})에 걸려 응답이 중간에 잘렸습니다 (finishReason=MAX_TOKENS).",
                               "--max-tokens 를 늘려 다시 실행하세요. 예: --max-tokens 1024") from None
            draft, errors, warns = None, [f"JSON 형식이 아님 ({e})"], []
        info(f"AI API 호출 {client.usage.calls}회째 응답 (finishReason={result.finish_reason}) - 규칙 위반 {len(errors)}건")
        if not errors or client.usage.calls >= client.max_calls:
            break
        info("형식 규칙 위반: " + "; ".join(errors) + " → 1회 재생성")
        messages += [("model", result.text), ("user", prompts.retry_prompt(errors))]
    if draft is None:
        raise ApiError("AI 응답을 JSON 으로 해석하지 못했습니다.", "--temperature 를 낮추거나(예: 0.1) 다시 실행하세요.")
    if errors:
        draft = polish(draft, conv)
    u = client.usage
    print(f"[DONE] {'커밋 메시지' if args.command == 'commit' else 'PR 초안'} 생성 완료 - API 호출 {u.calls}회, "
          f"모델 {u.model_version}, 입력 {u.prompt_tokens} / 출력 {u.output_tokens} 토큰, {u.seconds:.1f}초"
          + (f" (서버 과부하로 {u.busy_retries}번 다시 보냄)" if u.busy_retries else ""))

    # 5) 출력
    print(render(draft, conv))
    if args.save:
        text = commit_text(draft) if args.command == "commit" else f"{draft.title}\n\n{pr_body(draft)}"
        Path(args.save).write_text(text, encoding="utf-8")
        tip = f"git commit -F {args.save}" if args.command == "commit" else "PR 작성 화면에 붙여 넣기"
        info(f"{args.save} 에 저장했습니다 → 검토 후 {tip}")
    print("\n* AI 초안입니다. 내용이 실제 변경과 맞는지 검토한 뒤 사용하세요.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace") if os.environ.get("MSYSTEM") else stream.reconfigure(errors="replace")
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        return int(e.code) if isinstance(e.code, int) else int(ExitCode.USAGE)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    try:
        code: int = args.func(args)
        return code
    except GitGenError as e:
        print(f"[ERROR] {e.message}", file=sys.stderr)
        if e.hint:
            print(f"[HINT] {e.hint}", file=sys.stderr)
        return int(e.exit_code)
    except KeyboardInterrupt:
        print("\n[ERROR] 사용자가 중단했습니다.", file=sys.stderr)
        return 130
