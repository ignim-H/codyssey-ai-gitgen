"""Git 변경 사항 수집. 사용하는 명령은 git status / git diff 두 가지 (+ 루트 확인용 rev-parse)."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from gitgen.errors import GitError

STATUS_LABELS = {"M": "수정", "A": "추가", "D": "삭제", "R": "이름 변경", "C": "복사", "U": "충돌", "?": "새 파일(추적 안 됨)", "T": "형식 변경"}


@dataclass(frozen=True, slots=True)
class FileChange:
    path: str
    code: str          # 'M', 'A', 'D', 'R', '?', ...
    staged: bool

    @property
    def label(self) -> str:
        return STATUS_LABELS.get(self.code, self.code)


@dataclass(slots=True)
class ChangeSet:
    branch: str
    files: list[FileChange]
    diff: str                         # 원본 diff (안전 처리 전)
    stat: str                         # git diff --stat 결과
    source: str                       # 'staged' | 'working' | 'branch:<base>...HEAD'
    notes: list[str] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not self.files and not self.diff.strip()

    @property
    def diff_lines(self) -> int:
        return len(self.diff.splitlines())


def run_git(args: list[str], cwd: Path, ok_codes: tuple[int, ...] = (0,)) -> str:
    try:
        proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        raise GitError("git 명령을 찾을 수 없습니다.", "Git 을 설치하고 PATH 에 등록했는지 확인하세요: git --version") from None
    if proc.returncode not in ok_codes:
        raise GitError(f"git {' '.join(args)} 실패: {proc.stderr.strip() or proc.stdout.strip()}", "Git 저장소 루트에서 실행했는지 확인하세요.")
    return proc.stdout


def ensure_repo_root(cwd: Path) -> None:
    """CLI 는 Git 이 초기화된 프로젝트 루트에서 실행해야 한다."""
    try:
        top = run_git(["rev-parse", "--show-toplevel"], cwd).strip()
    except GitError:
        raise GitError("Git 저장소가 아닙니다.", "git init 된 프로젝트 루트 폴더로 이동해서 실행하세요.") from None
    if Path(top).resolve() != cwd.resolve():
        raise GitError(f"프로젝트 루트가 아닌 하위 폴더에서 실행했습니다: {cwd}", f"루트 폴더에서 실행하세요: cd {top}")


def parse_status(text: str) -> tuple[str, list[FileChange]]:
    """git status --porcelain=v1 --branch 출력 → (브랜치, 파일 목록)"""
    branch = "(알 수 없음)"
    files: list[FileChange] = []
    for line in text.splitlines():
        if line.startswith("## "):
            head = line[3:]
            if head.startswith("No commits yet on "):
                branch = head[len("No commits yet on "):]
            else:
                branch = head.split("...")[0].split(" ")[0]
            continue
        if len(line) < 4:
            continue
        x, y, path = line[0], line[1], line[3:]
        if " -> " in path:                    # 이름 변경: "old -> new"
            path = path.split(" -> ", 1)[1]
        path = path.strip('"')
        if x == "?" and y == "?":
            files.append(FileChange(path, "?", staged=False))
            continue
        if x not in (" ", "?"):
            files.append(FileChange(path, x, staged=True))
        if y not in (" ", "?"):
            files.append(FileChange(path, y, staged=False))
    return branch, files


def collect_for_commit(cwd: Path, include_untracked: bool = False) -> ChangeSet:
    """커밋용: 스테이징된 변경이 있으면 그것만(실제로 커밋될 내용), 없으면 작업 폴더 변경."""
    branch, files = parse_status(run_git(["status", "--porcelain=v1", "--branch"], cwd))
    staged = [f for f in files if f.staged]
    notes: list[str] = []
    if staged:
        diff = run_git(["diff", "--cached", "--no-color", "--no-ext-diff"], cwd)
        stat = run_git(["diff", "--cached", "--stat", "--no-color"], cwd)
        source, picked = "staged", staged
        if any(not f.staged for f in files):
            notes.append("스테이징된 변경만 사용했습니다 (git add 하지 않은 변경은 이번 커밋에 들어가지 않으므로 제외).")
    else:
        diff = run_git(["diff", "--no-color", "--no-ext-diff"], cwd)
        stat = run_git(["diff", "--stat", "--no-color"], cwd)
        source, picked = "working", files
        untracked = [f for f in files if f.code == "?"]
        if untracked and include_untracked:
            for f in untracked:   # 새 파일은 git diff 에 안 나오므로 --no-index 로 내용 diff 를 만든다
                diff += run_git(["diff", "--no-color", "--no-index", "--", "/dev/null", f.path], cwd, ok_codes=(0, 1))
        elif untracked:
            notes.append(f"추적하지 않는 새 파일 {len(untracked)}개는 이름만 전달했습니다 (내용까지 보내려면 --include-untracked).")
    return ChangeSet(branch=branch, files=picked, diff=diff, stat=stat, source=source, notes=notes)


def collect_for_pr(cwd: Path, base: str) -> ChangeSet:
    """PR 용: base 브랜치에서 갈라진 뒤 현재 브랜치에 쌓인 변경 (git diff base...HEAD)."""
    branch, files = parse_status(run_git(["status", "--porcelain=v1", "--branch"], cwd))
    notes: list[str] = []
    if branch == base:
        notes.append(f"현재 브랜치가 기준 브랜치({base})와 같아서, 커밋하지 않은 작업 폴더 변경으로 PR 초안을 만듭니다.")
        cs = collect_for_commit(cwd)
        cs.notes = notes + cs.notes
        return cs
    try:
        diff = run_git(["diff", "--no-color", "--no-ext-diff", f"{base}...HEAD"], cwd)
        stat = run_git(["diff", "--stat", "--no-color", f"{base}...HEAD"], cwd)
        names = run_git(["diff", "--name-status", "--no-color", f"{base}...HEAD"], cwd)
    except GitError:
        raise GitError(f"기준 브랜치 '{base}' 와 비교할 수 없습니다.", "기준 브랜치 이름을 --base 로 지정하세요. 예: --base main") from None
    changed = [FileChange(line.split("\t")[-1], line[0], staged=True) for line in names.splitlines() if "\t" in line]
    if any(True for f in files if f.code != "?"):
        notes.append("커밋하지 않은 변경이 있습니다. PR 초안에는 커밋된 내용만 반영했습니다.")
    return ChangeSet(branch=branch, files=changed, diff=diff, stat=stat, source=f"branch:{base}...HEAD", notes=notes)
