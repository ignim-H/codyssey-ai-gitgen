"""Gemini REST API 호출 (표준 라이브러리 urllib 만 사용).

요청 구성 → 전송 → 응답 처리 → 예외 대응을 한 클래스에 모았다.
  - 키는 환경변수에서만 읽고, 헤더(x-goog-api-key)로 보낸다 (URL 에 넣지 않아 로그·기록에 남지 않음)
  - 호출 횟수를 세고 한도(max_calls)를 넘으면 더 부르지 않는다 → 비용 폭주 방지
  - 서버가 바쁠 때(HTTP 503/429)는 정해진 간격으로 최대 2번만 다시 보낸다 (BUSY_WAITS). 무한 재시도는 하지 않는다
"""

from __future__ import annotations

import json
import os
import socket
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

from gitgen import __version__
from gitgen.config import API_KEY_ENV
from gitgen.errors import ApiError, ApiKeyMissing

API_BASE = os.environ.get("GITGEN_API_BASE", "https://generativelanguage.googleapis.com")
BUSY_CODES = (429, 503)          # 서버 과부하·분당 한도: 잠깐 기다리면 풀리는 경우가 많다
BUSY_WAITS = (5.0, 15.0)         # 재시도 전 대기(초). 2번까지만 → 최악의 경우 20초 더 기다리고 원인·힌트와 함께 멈춤


def read_api_key() -> str:
    for name in API_KEY_ENV:
        value = os.environ.get(name, "").strip()
        if value:
            return value
    raise ApiKeyMissing(
        f"{API_KEY_ENV[0]} 환경변수가 설정되지 않았습니다.",
        "예) macOS/Linux: export AI_API_KEY=\"YOUR_KEY\"   Windows PowerShell: $env:AI_API_KEY=\"YOUR_KEY\"   "
        "(키 값은 코드나 저장소에 넣지 마세요)",
    )


@dataclass(slots=True)
class Usage:
    calls: int = 0
    prompt_tokens: int = 0
    output_tokens: int = 0
    thought_tokens: int = 0
    model_version: str = ""
    seconds: float = 0.0
    busy_retries: int = 0     # 과부하(503/429)로 다시 보낸 횟수. 실패 응답이라 생성 결과·토큰은 없다


@dataclass(slots=True)
class LlmResult:
    text: str
    finish_reason: str
    raw: dict[str, Any] = field(default_factory=dict)


class GeminiClient:
    def __init__(self, model: str, temperature: float, max_tokens: int, timeout: float = 60.0, max_calls: int = 2) -> None:
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.max_calls = max_calls
        self.usage = Usage()

    def build_body(self, system: str, messages: list[tuple[str, str]], schema: dict[str, Any]) -> dict[str, Any]:
        config: dict[str, Any] = {
            "temperature": self.temperature,
            "maxOutputTokens": self.max_tokens,
            "responseMimeType": "application/json",
            "responseSchema": schema,
        }
        if self.model.startswith("gemini-2.5-flash"):
            # 2.5 Flash 는 '생각' 토큰도 maxOutputTokens 에서 빠져나간다 → 짧은 글쓰기에는 생각을 끄면 잘리지 않고 빠르다
            config["thinkingConfig"] = {"thinkingBudget": 0}
        elif self.model.startswith("gemini-3") and "flash-lite" in self.model:
            # 3.x 는 thinkingBudget 대신 thinkingLevel. 짧은 글쓰기라 가장 낮은 단계(minimal)로 빠르고 잘리지 않게
            config["thinkingConfig"] = {"thinkingLevel": "minimal"}
        return {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": role, "parts": [{"text": text}]} for role, text in messages],
            "generationConfig": config,
        }

    def generate(self, system: str, messages: list[tuple[str, str]], schema: dict[str, Any]) -> LlmResult:
        if self.usage.calls >= self.max_calls:
            raise ApiError(f"1회 실행 호출 한도({self.max_calls}회)에 도달해 더 호출하지 않습니다.", "--max-calls 로 한도를 바꿀 수 있습니다.")
        key = read_api_key()
        url = f"{API_BASE}/v1beta/models/{self.model}:generateContent"
        body = json.dumps(self.build_body(system, messages, schema)).encode("utf-8")
        req = urllib.request.Request(url, data=body, method="POST", headers={
            "Content-Type": "application/json",
            "x-goog-api-key": key,
            "User-Agent": f"ai-gitgen/{__version__}",   # 기본 Python User-Agent 를 막는 서비스가 있어 이름을 밝힌다
        })
        self.usage.calls += 1
        start = time.perf_counter()
        try:
            for attempt in range(len(BUSY_WAITS) + 1):
                try:
                    with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                    break
                except urllib.error.HTTPError as e:
                    if e.code not in BUSY_CODES or attempt == len(BUSY_WAITS):
                        raise self._http_error(e) from None
                    wait = BUSY_WAITS[attempt]
                    self.usage.busy_retries += 1
                    print(f"[WARN] AI 서버가 바쁩니다 (HTTP {e.code}) - {wait:.0f}초 뒤 같은 요청을 다시 보냅니다 "
                          f"({attempt + 1}/{len(BUSY_WAITS)})", file=sys.stderr, flush=True)
                    time.sleep(wait)
        except (socket.timeout, TimeoutError):
            raise ApiError(f"{self.timeout:.0f}초 동안 응답이 없어 중단했습니다 (타임아웃).", "네트워크 상태를 확인하거나 --timeout 을 늘려 다시 실행하세요.") from None
        except urllib.error.URLError as e:
            raise ApiError(f"AI API 서버에 연결하지 못했습니다: {e.reason}", "인터넷 연결, 프록시·방화벽 설정을 확인하세요.") from None
        finally:
            self.usage.seconds += time.perf_counter() - start
        return self._parse(data)

    def _parse(self, data: dict[str, Any]) -> LlmResult:
        meta = data.get("usageMetadata", {})
        self.usage.prompt_tokens += int(meta.get("promptTokenCount", 0))
        self.usage.output_tokens += int(meta.get("candidatesTokenCount", 0))
        self.usage.thought_tokens += int(meta.get("thoughtsTokenCount", 0))
        self.usage.model_version = data.get("modelVersion", self.model)
        block = data.get("promptFeedback", {}).get("blockReason")
        if block:
            raise ApiError(f"입력이 안전 정책으로 차단되었습니다 ({block}).", "diff 에 민감하거나 부적절한 내용이 있는지 확인하세요 (--safe-mode 권장).")
        candidates = data.get("candidates") or []
        if not candidates:
            raise ApiError("응답에 생성 결과(candidates)가 없습니다.", "잠시 뒤 다시 실행하거나 --model 을 바꿔 보세요.")
        cand = candidates[0]
        finish = cand.get("finishReason", "")
        text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []) if not p.get("thought"))
        if not text.strip():
            if finish == "MAX_TOKENS":
                raise ApiError("출력 토큰 한도에 걸려 내용이 비어 있습니다 (finishReason=MAX_TOKENS).", "--max-tokens 를 늘려 다시 실행하세요. 예: --max-tokens 2048")
            raise ApiError(f"응답 본문이 비어 있습니다 (finishReason={finish or '없음'}).", "잠시 뒤 다시 실행하세요.")
        return LlmResult(text=text, finish_reason=finish, raw=data)

    def _http_error(self, e: urllib.error.HTTPError) -> ApiError:
        try:
            detail = json.loads(e.read().decode("utf-8")).get("error", {})
        except (ValueError, OSError):
            detail = {}
        message = detail.get("message", e.reason)
        status = detail.get("status", "")
        hints = {
            400: "요청 형식이나 파라미터 문제입니다. 'API key not valid' 면 키 값을 다시 확인하세요.",
            401: "인증 실패: API 키가 틀렸거나 폐기되었습니다. 발급 화면에서 키를 확인하세요.",
            403: "권한 문제: 키에 이 API 사용 권한이 없거나, 지역·프로젝트 설정으로 막혔습니다.",
            404: "모델 이름을 찾을 수 없습니다. --model 값을 확인하세요 (예: gemini-3.5-flash-lite).",
            429: "호출 한도 초과(무료 등급의 분당/일일 한도). 자동 재시도(2번)도 실패했습니다. 잠시 기다린 뒤 다시 실행하세요.",
            500: "AI 서버 내부 오류입니다. 잠시 뒤 다시 실행하세요.",
            503: "AI 서버가 바쁩니다(과부하). 자동 재시도(2번)도 실패했습니다. 잠시 뒤 다시 실행하거나 --model 로 다른 모델을 쓰세요.",
        }
        if e.code == 400 and "API key" in str(message):
            hint = "API 키가 올바르지 않습니다. 환경변수 AI_API_KEY 값을 확인하고, 노출된 키라면 폐기 후 새로 발급하세요."
        else:
            hint = hints.get(e.code, "응답 상태 코드와 메시지를 확인하세요.")
        return ApiError(f"AI API 오류 HTTP {e.code} {status}: {message}", hint, status=e.code)
