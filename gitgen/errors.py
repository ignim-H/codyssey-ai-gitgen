"""오류와 종료 코드. 모든 오류는 '원인 + 해결 힌트' 를 가진다."""

from __future__ import annotations

from enum import IntEnum


class ExitCode(IntEnum):
    OK = 0
    ERROR = 1          # 일반 오류 (출력 형식을 끝내 맞추지 못함 등)
    USAGE = 2          # 옵션 사용법 오류
    NOT_GIT = 3        # Git 저장소가 아니거나 루트가 아님
    NO_API_KEY = 4     # API 키 환경변수 없음
    API = 5            # AI API 호출 실패 (네트워크·인증·한도 등)


class GitGenError(Exception):
    exit_code: ExitCode = ExitCode.ERROR

    def __init__(self, message: str, hint: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint


class UsageError(GitGenError):
    exit_code = ExitCode.USAGE


class GitError(GitGenError):
    exit_code = ExitCode.NOT_GIT


class ApiKeyMissing(GitGenError):
    exit_code = ExitCode.NO_API_KEY


class ApiError(GitGenError):
    exit_code = ExitCode.API

    def __init__(self, message: str, hint: str | None = None, status: int | None = None) -> None:
        super().__init__(message, hint)
        self.status = status
