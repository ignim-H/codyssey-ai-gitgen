# ai-gitgen: 고친 코드 설명을 AI 가 대신 써 주는 도우미

`git status`와 `git diff`를 읽어서 AI(Google Gemini API)가 **변경 요약, 커밋 메시지, PR 제목·본문 초안**을 만들어 주는 터미널 CLI입니다.

- 외부 라이브러리 없이 Python 3.10 이상의 표준 라이브러리만으로 동작합니다. HTTP 호출은 `urllib`을 씁니다.
- 한 번 실행으로 끝까지 진행합니다: **Git 수집 → 안전 처리(마스킹·전송 한도) → AI 호출 → 형식 검증·다듬기 → 출력**.
- AI 결과는 그대로 믿지 않습니다. 길이와 템플릿 규칙을 코드로 검사하고, 어기면 **딱 1번만** 다시 생성합니다. 그래도 어기면 후처리로 맞춥니다.
- 자동으로 `git commit`, `git push`, PR 생성까지 하지 않습니다. **초안 출력까지만** 하고, 적용은 사람이 검토한 뒤에 합니다.

> 실제 API 로 실행한 출력 원문은 [docs/run-examples.md](docs/run-examples.md)에 있습니다.

## 목차
1. [설치와 실행](#1-설치와-실행)
2. [API 키 환경변수 설정](#2-api-키-환경변수-설정)
3. [사용법과 옵션](#3-사용법과-옵션)
4. [출력 예시](#4-출력-예시)
5. [동작 흐름: 요청 구성 → 응답 처리 → 예외 대응](#5-동작-흐름-요청-구성--응답-처리--예외-대응)
6. [파라미터가 결과에 주는 영향](#6-파라미터가-결과에-주는-영향)
7. [프롬프트 설계](#7-프롬프트-설계)
8. [출력 검증과 다듬기](#8-출력-검증과-다듬기)
9. [민감정보와 안전 모드](#9-민감정보와-안전-모드)
10. [비용·요청 횟수와 권장 사용법](#10-비용요청-횟수와-권장-사용법)
11. [팀 컨벤션 적용 (보너스)](#11-팀-컨벤션-적용-보너스)
12. [실제 저장소에 적용한 PR (보너스)](#12-실제-저장소에-적용한-pr-보너스)
13. [구조와 테스트](#13-구조와-테스트)

---

## 1. 설치와 실행

```bash
git clone https://github.com/ignim-H/codyssey-ai-gitgen.git
cd codyssey-ai-gitgen          # 설치할 패키지 없음 (pip install 불필요)

# 다른 프로젝트에서 쓰려면: 그 프로젝트의 "루트 폴더"로 이동해서 실행
cd ~/my-project
python ~/codyssey-ai-gitgen/main.py commit
python ~/codyssey-ai-gitgen/main.py pr --base main
```

- Python 3.10 이상과 Git이 필요합니다. 버전은 `python --version`, `git --version`으로 확인하세요.
- **반드시 Git 저장소의 루트 폴더에서 실행해야 합니다.** 하위 폴더나 Git이 아닌 폴더에서 실행하면 이유와 해결 방법을 알려 주고 종료합니다(종료 코드 3).

## 2. API 키 환경변수 설정

키는 **환경변수 `AI_API_KEY`**로만 읽습니다(없으면 `GEMINI_API_KEY`를 봅니다). 코드, 설정 파일, 저장소에는 넣지 않습니다.

```bash
# macOS / Linux (현재 터미널에서만 유지)
export AI_API_KEY="발급받은_키"

# Windows PowerShell (현재 창에서만)
$env:AI_API_KEY = "발급받은_키"

# Windows 에서 계속 쓰려면 (사용자 환경변수에 저장, 새 터미널부터 적용)
#   키를 명령줄에 쓰지 않도록 화면에 보이지 않게 입력받아 저장한다
$k = Read-Host "AI_API_KEY" -AsSecureString
[Environment]::SetEnvironmentVariable("AI_API_KEY", [Net.NetworkCredential]::new("", $k).Password, "User")
```

| 방법 | 키가 남는 곳 | 주의 |
| --- | --- | --- |
| `export` / `$env:` | 그 터미널 프로세스의 메모리 | 창을 닫으면 사라집니다. 명령을 직접 치면 **셸 기록**(`~/.bash_history`, PSReadLine 기록)에 키가 남을 수 있습니다 |
| 사용자 환경변수(위 PowerShell) | Windows 레지스트리 `HKCU\Environment` | 같은 사용자로 실행한 프로그램은 모두 읽을 수 있습니다 |
| `.env` 파일 | 디스크 파일 | 이 도구는 `.env`를 읽지 않습니다. 쓴다면 반드시 `.gitignore`에 넣으세요 |

- 이 도구는 키를 **HTTP 헤더(`x-goog-api-key`)로만** 보냅니다. URL에 넣지 않아서 로그나 프록시 기록에 남지 않습니다.
- 키가 노출되었으면 발급 화면(Google AI Studio → API keys)에서 **그 키를 삭제하고 새로 발급**하세요.
- 키를 발급받을 때 확인한 데이터 사용 정책: 무료 등급은 입력과 출력이 Google의 제품 개선에 사용될 수 있습니다. 그래서 안전 모드(§9)로 비밀값과 개인정보를 가린 뒤에만 보냅니다.

## 3. 사용법과 옵션

```bash
python main.py commit                      # 스테이징된 변경(없으면 작업 폴더 변경) → 커밋 메시지
python main.py commit --why "변경 이유"     # 작성자가 아는 맥락을 추가 → 본문/Why 품질 향상
python main.py commit --save msg.txt       # 저장 후 검토 → git commit -F msg.txt
python main.py pr --base main              # main 에서 갈라진 뒤 쌓인 커밋(git diff main...HEAD) → PR 초안
python main.py commit --dry-run --show-prompt   # AI 를 부르지 않고 보낼 내용만 확인 (키 불필요, 호출 0회)
```

| 옵션 | 기본값 | 설명 |
| --- | --- | --- |
| `--model` / `-model` | `gemini-3.5-flash-lite` (환경변수 `AI_MODEL`로도 지정) | 사용할 모델. 처음엔 `gemini-2.5-flash` 였지만 2026-12 기준 신규 사용자에게 404 라서 바꿈 |
| `--temperature` / `-temperature` | `0.3` | 0~2. 낮을수록 같은 입력에 같은 결과 |
| `--max-tokens` / `-max-tokens` | commit `1024`, pr `2048` | 출력 토큰 상한 (64~8192) |
| `--why` | - | 변경 이유(사람만 아는 맥락) |
| `--lang` | `ko` | 결과 언어 `ko` / `en` |
| `--base` (pr) | `main` | 비교 기준 브랜치 |
| `--include-untracked` (commit) | 꺼짐 | 추적하지 않는 새 파일의 내용도 포함 |
| `--safe-mode` / `--no-safe-mode` | **켜짐** | 민감정보 마스킹 + 전송 한도 |
| `--max-files`, `--max-lines` | `10`, `200` | 안전 모드의 전송 한도 |
| `--max-calls` | `2` | 1회 실행의 최대 API 호출 수 (생성 1 + 재생성 1) |
| `--no-retry` | - | 재생성 없이 호출 1회로 고정 (형식 위반은 후처리) |
| `--timeout` | `60` | 응답 대기 초 |
| `--convention`, `--no-convention` | 루트의 `.ai-gitgen.json` | 팀 컨벤션 파일 |
| `--dry-run`, `--show-prompt` | - | 호출 없이 / 프롬프트 전체 출력 |
| `--save PATH` | - | 결과를 파일로 저장 |

종료 코드: `0` 성공 · `1` 일반 오류 · `2` 사용법 오류 · `3` Git 저장소가 아니거나 루트가 아님 · `4` API 키 없음 · `5` AI API 호출 실패.

## 4. 출력 예시

아래는 실제 API로 실행한 결과에서 옮겼습니다. 전체는 [docs/run-examples.md](docs/run-examples.md)에 있습니다.

<!-- EXAMPLES:START -->
**커밋 메시지 생성**

````text
$ python main.py commit --why "구두점이 붙은 단어를 따로 세는 버그가 있었고, 자주 나온 단어도 보고 싶었다"
[INFO] Git status 수집 완료: 2개 파일 변경 감지 (staged)
[INFO] Git diff 수집 완료: 59줄
[SAFE] 안전 모드 ON: 마스킹 0건, 민감 파일 제외 0개, diff 59줄 → 59줄 전송
[INFO] 컨벤션: 기본 (Conventional Commits) [내장 기본값]
[INFO] AI API 요청 중... (model=gemini-3.5-flash-lite, temperature=0.3, max_tokens=1024)
[INFO] AI API 호출 1회째 응답 (finishReason=STOP) - 규칙 위반 0건
[DONE] 커밋 메시지 생성 완료 - API 호출 1회, 모델 gemini-3.5-flash-lite, 입력 1058 / 출력 203 토큰, 1.4초

============================================================
 변경 요약
============================================================
- 정규식을 이용해 구두점을 제외한 단어 개수를 세도록 count_words 함수를 수정함
- 가장 많이 나온 단어를 반환하는 top_words 함수를 추가함
- 단어 카운트 기능 검증을 위한 테스트 코드를 추가함

--- Commit Message -----------------------------------------
fix: 구두점 제외 단어 계수 및 상위 빈도 단어 추출 기능 추가

- wordcount.py에서 정규식 패턴을 적용하여 구두점이 포함된 단어가 잘못 카운트되는 문제를 수정
- wordcount.py에 빈도가 높은 상위 단어 n개를 반환하는 top_words 함수와 관련 출력 로직을 추가
- test_wordcount.py를 새로 추가하여 count_words와 top_words의 동작을 검증함
------------------------------------------------------------

[검증] 제목 37자 (권장 50 / 최대 72) ✓ / 본문 불릿 3개 (1~4) ✓

* AI 초안입니다. 내용이 실제 변경과 맞는지 검토한 뒤 사용하세요.
(종료 코드 0)
````

**PR 제목/본문 생성**

````text
$ python main.py pr --base main
[INFO] 현재 브랜치: feature/top-words-limit (기준: main)
[INFO] Git status 수집 완료: 2개 파일 변경 감지 (branch:main...HEAD)
[INFO] Git diff 수집 완료: 29줄
[SAFE] 안전 모드 ON: 마스킹 0건, 민감 파일 제외 0개, diff 29줄 → 29줄 전송
[INFO] 컨벤션: 기본 (Conventional Commits) [내장 기본값]
[INFO] AI API 요청 중... (model=gemini-3.5-flash-lite, temperature=0.3, max_tokens=2048)
[INFO] AI API 호출 1회째 응답 (finishReason=STOP) - 규칙 위반 0건
[DONE] PR 초안 생성 완료 - API 호출 1회, 모델 gemini-3.5-flash-lite, 입력 749 / 출력 225 토큰, 1.5초

============================================================
 변경 요약
============================================================
- 상위 빈도 단어 출력을 조절할 수 있도록 제한 개수 인자를 추가했다.

--- PR Title -----------------------------------------------
feat: 상위 빈도 단어 출력 개수 제한 기능 추가

--- PR Body ------------------------------------------------
## Why
- 표준 입력의 단어 수뿐만 아니라 자주 나온 단어를 확인하는 기능을 확장하기 위함이다.

## What
- wordcount.py에서 sys.argv를 통해 상위 단어 개수 인자 n을 입력받도록 수정했다.
- wordcount.py의 top_words 함수 호출 시 인자 n을 전달하도록 변경했다.
- README.md에 상위 5개 단어를 출력하는 사용 예시를 추가했다.

## How to Test
- echo "a b a" | python wordcount.py 5 명령어를 실행하여 상위 빈도 단어 출력 개수가 반영되는지 확인한다.
------------------------------------------------------------

[검증] PR 제목 29자 (최대 80) ✓ / ## Why 불릿 1개 ✓ / ## What 불릿 3개 ✓ / ## How to Test 불릿 1개 ✓

* AI 초안입니다. 내용이 실제 변경과 맞는지 검토한 뒤 사용하세요.
(종료 코드 0)
````
<!-- EXAMPLES:END -->

**오류 상황** (원인 + 해결 힌트, 스택트레이스 없음)

```text
$ python main.py commit            # AI_API_KEY 미설정
[ERROR] AI_API_KEY 환경변수가 설정되지 않았습니다.
[HINT] 예) macOS/Linux: export AI_API_KEY="YOUR_KEY"   Windows PowerShell: $env:AI_API_KEY="YOUR_KEY"   (키 값은 코드나 저장소에 넣지 마세요)

$ python main.py commit            # 변경 없음
[INFO] 변경 사항이 없습니다. 커밋 메시지를 생성하지 않고 종료합니다.
```

## 5. 동작 흐름: 요청 구성 → 응답 처리 → 예외 대응

```text
python main.py commit
 ├ 1) gitinfo   git rev-parse(루트 확인) → git status --porcelain → git diff --cached (없으면 git diff) + --stat
 ├ 2) safety    민감 파일 제외 → 정규식 마스킹 → 최대 10파일 / 200줄로 자르기  → "[SAFE] 마스킹 3건 …" 보고
 ├ 3) prompts   system(역할·규칙) + user(브랜치·파일 목록·통계·변경 이유·diff) + JSON 스키마
 ├ 4) llm       POST /v1beta/models/{model}:generateContent   (헤더 x-goog-api-key, User-Agent)
 │              응답: candidates[0].content.parts[].text · finishReason · usageMetadata(토큰) · modelVersion
 ├ 5) validate  JSON 파싱 → 규칙 검사 → 위반이면 "무엇을 어겼는지" 를 붙여 1회 재생성 → 그래도면 후처리
 └ 6) render    === 변경 요약 === / --- Commit Message --- / [검증] … / [다듬음] …
```

| 실패 | 알아내는 방법 | 사용자에게 보여 주는 것 |
| --- | --- | --- |
| 키 없음 | 환경변수 확인 (요청 전) | 설정 방법 (종료 4) |
| 400 `API key not valid` | HTTP 400 + 메시지 | 키 확인, 노출 시 폐기·재발급 |
| 401 / 403 | 상태 코드 | 인증 실패 / 권한·지역 문제 |
| 404 | 상태 코드 | 모델 이름 확인 |
| 429 / 503 | 상태 코드 (`RESOURCE_EXHAUSTED` / `UNAVAILABLE`) | **5초, 15초 뒤 같은 요청을 최대 2번 자동으로 다시 보냄** (`[WARN]` 표시). 그래도 실패하면 원인·힌트와 함께 종료 5 |
| 500 | 상태 코드 | 서버 내부 문제, 잠시 뒤 다시 실행 (자동 재시도 안 함) |
| 네트워크 끊김 | `URLError` | 인터넷·프록시 확인 |
| 타임아웃 | `socket.timeout` | `--timeout` 늘리기 |
| 안전 정책 차단 | `promptFeedback.blockReason` | 입력 내용 확인 |
| 출력이 잘림 | `finishReason=MAX_TOKENS` | `--max-tokens` 늘리기 (재생성하지 않음: 같은 한도면 또 잘림) |
| 형식 위반 | 코드 검증 | 1회 재생성 → 후처리 + `[다듬음]` 표시 |

## 6. 파라미터가 결과에 주는 영향

| 파라미터 | 하는 일 | 이 도구에서 고른 값과 이유 |
| --- | --- | --- |
| `temperature` | 다음 단어를 고를 때 얼마나 "모험" 하는지. 0이면 가장 그럴듯한 단어만 골라 매번 거의 같은 결과, 높을수록 표현이 다양해지지만 규칙을 어기거나 없는 내용을 지어낼 가능성도 커짐 | **0.3**: 커밋 메시지는 사실 전달이 목적이라 낮게. 0은 표현이 너무 딱딱해서 약간만 올림 |
| `max_tokens` (`maxOutputTokens`) | 출력 길이의 상한. 길이를 "맞춰" 주지는 않고 넘으면 **잘라 버림** | commit 1024 / pr 2048: JSON 이 끝까지 나올 만큼 넉넉히. 길이 규칙(50자, 80자)은 프롬프트와 검증으로 지킨다 |
| `model` | 품질·속도·무료 한도가 모델마다 다름 | Flash 계열: 짧은 글쓰기에 충분하고 빠르며 무료 한도가 넉넉함 |
| `responseMimeType` + `responseSchema` | JSON 형식으로만 답하게 강제 | 섹션 누락을 코드가 바로 잡아낼 수 있음 |
| `thinkingConfig` | 모델의 "생각" 토큰 | 3.x Flash-Lite 는 `thinkingLevel: minimal`, 2.5 Flash 는 `thinkingBudget: 0`. 생각 토큰도 `maxOutputTokens` 를 써서 본문이 잘리는 문제 방지 |

실제로 같은 변경에 `temperature 0.0`과 `1.5`를 각각 실행해 비교한 결과는 [docs/run-examples.md §2](docs/run-examples.md#2-파라미터에-따른-차이-같은-변경-같은-프롬프트)에 있습니다. `max_tokens 64`로 잘리는 사례도 함께 있습니다.

## 7. 프롬프트 설계

| 원칙 | 프롬프트에 넣은 것 | 이유 |
| --- | --- | --- |
| 역할과 근거 제한 | "주어진 git 변경 사항만 근거로", "diff 에 없는 내용(테스트를 돌렸다는 말, 이슈 번호, 성능 수치)은 지어내지 않는다" | AI 가 가장 자주 틀리는 부분이 '있을 법한 말' 을 지어내는 것 |
| 규칙은 숫자로 | "제목 50자 이내 목표, 72자 초과 금지", "불릿 1~4개", "파일 이름 1~3개 언급" | '짧게' 는 해석이 갈리지만 숫자는 검증할 수 있음 |
| 맥락 함께 주기 | 브랜치 이름, `git status` 파일 목록(추가/수정/삭제), `git diff --stat`, `--why` | diff 만으로는 '왜' 를 알 수 없음 → Why 섹션 품질의 핵심 |
| 형식 강제 | JSON 스키마 (`title`, `body[]` / `why[]`, `what[]`, `how_to_test[]`) | 템플릿(제목, `## Why` 등)은 **코드가** 조립 → 헤더 누락이 원천적으로 없음 |
| 마스킹 존중 | "`[MASKED:...]` 는 추측·복원하지 않는다" | 가린 값을 AI 가 그럴듯하게 채워 넣는 것 방지 |
| 재생성 피드백 | "이전 답변이 아래 규칙을 어겼다: 커밋 제목 81자 → 최대 72자" | 무엇을 고칠지 정확히 알려 줘야 두 번째 호출에서 고쳐짐 |

## 8. 출력 검증과 다듬기

| 규칙 | 기준 | 어기면 |
| --- | --- | --- |
| 커밋 제목 | 50자 권장, **최대 72자**, `type: 요약` 형식, 끝에 마침표 없음 | 72자 초과·형식 위반 → 재생성 → 단어 단위로 자르기 / `chore:` 붙이고 `[다듬음]` 표시. 50~72자는 경고만 |
| 커밋 본문 | 불릿 1~4개, 파일·모듈 이름 언급 | 재생성 → 개수 맞춤 |
| PR 제목 | **최대 80자**, 1줄 | 재생성 → 자르기 |
| PR 본문 | `## Why`, `## What`, `## How to Test` 필수, 각 1개 이상 불릿. 컨벤션에 추가 섹션(예: `## Checklist`)이 있으면 그 섹션도 1개 이상 | 재생성 → 빈 섹션에 "(검토 필요: 직접 채워 주세요)" |

검증하는 이유는 이렇습니다.
- AI 결과는 확률적이라 **대부분 맞지만 가끔 어깁니다.** 커밋 제목은 `git log --oneline`, GitHub 목록, 메일 제목에서 72자 정도에서 잘립니다. PR 템플릿 섹션이 빠지면 리뷰어가 테스트 방법을 찾을 수 없습니다.
- 그래서 **"규칙은 코드가 보장"** 하고, AI 는 내용만 채우게 했습니다.
- 출력 맨 아래 `[검증]` 줄에서 사람이 한눈에 확인할 수 있습니다.

## 9. 민감정보와 안전 모드

`git diff`에는 실수로 넣은 API 키, 비밀번호, 이메일 같은 개인정보가 섞일 수 있습니다. 그래서 **안전 모드를 기본으로 켜 두었습니다**(`--no-safe-mode`로만 끌 수 있음).

| 정책 | 기준 (숫자) | 설정으로 바꾸기 |
| --- | --- | --- |
| 민감 파일은 내용 통째로 제외 | `.env*`, `*.pem`, `*.key`, `id_rsa*`, `id_ed25519*`, `*.p12`, `*.pfx`, `credentials*`, `*secret*` | `safe_mode.extra_exclude` |
| 정규식 마스킹 | Google/AWS/OpenAI/GitHub/Slack 키, JWT, 개인키 블록, `password=`·`token:` 같은 대입문(변수 이름은 남기고 값만 가림), 이메일, 휴대폰 번호, 주민등록번호 | `safe_mode.extra_patterns` (이름: 정규식), `safe_mode.disable_patterns` |
| 전송 한도 | **최대 10개 파일, 최대 200줄** (넘으면 잘라내고 몇 줄을 뺐는지 표시) | `safe_mode.max_files`, `max_lines` 또는 `--max-files`, `--max-lines` |

```text
[SAFE] 안전 모드 ON: 마스킹 4건 (email 1, google_api_key 1, phone_kr 1, secret_assignment 1), 민감 파일 제외 1개 (.env), diff 17줄 → 12줄 전송
```

안전 모드 ON/OFF 일 때 **실제로 보내지는 내용**의 비교는 [docs/run-examples.md §3](docs/run-examples.md#3-안전-모드-on--off-보너스-안전-모드-고도화)에 있습니다. 비교에는 가짜 비밀값을 썼고, AI 를 부르지 않는 `--dry-run`으로 비교했습니다. 정규식이 틀린 설정은 실행 전에 오류로 알려 줍니다.

## 10. 비용·요청 횟수와 권장 사용법

- **호출 수 상한**: `commit`과 `pr`은 기본 **1회** 호출합니다. 형식을 어겼을 때만 1회 더 해서 최대 2회입니다(`--max-calls`). 호출 수와 토큰 사용량은 매번 출력합니다.
  - 예: `[DONE] … API 호출 1회, 모델 …, 입력 812 / 출력 143 토큰, 2.1초`
- **무료 등급 한도·과부하**: 분당·일일 요청 수에 한도가 있습니다. 429(한도)나 503(과부하)이 오면 5초·15초 뒤 **최대 2번만** 다시 보냅니다. 실패 응답이라 토큰은 쓰지 않습니다. 그래도 안 되면 멈추고 "잠시 뒤 다시 실행"을 안내합니다. 무한 재시도는 하지 않습니다.
- **입력 토큰 줄이기**: 안전 모드의 200줄 한도가 비용과 품질을 함께 지킵니다. 큰 변경은 커밋을 쪼개는 것이 메시지 품질에도 좋습니다.
- **먼저 `--dry-run`**: 무엇이 전송되는지 보고 나서 실제로 실행하세요.
- **결과는 초안**: 출력 마지막의 안내처럼 검토한 뒤 `git commit -F`로 적용하세요. 도구가 직접 커밋하거나 push 하지 않습니다.

## 11. 팀 컨벤션 적용 (보너스)

이전 미션 저장소 4곳(codyssey-budget-app, codyssey-study-log, codyssey-portfolio, codyssey-mini-npu)의 커밋 60여 개를 분석해서 아래처럼 정리했습니다.

<!-- CONVENTION:START -->
| 항목 | 분석 결과 → 컨벤션 |
| --- | --- |
| prefix | 첫 글자 대문자 `Feat:` `Fix:` `Docs:` `Refactor:` `Style:` `Test:` `Perf:` `Chore:` (+ 병합은 `Merge:`) |
| 스코프 | 보너스 작업은 `Feat(보너스):` 처럼 괄호 스코프 |
| 요약 | 한국어 명사형, 핵심 세부는 괄호로 덧붙임: `Feat: CSV import/export (고정 스키마, export 기간 조건 필수)` |
| PR | Why / What / How to Test + **Checklist** 섹션 |
<!-- CONVENTION:END -->

이 규칙을 [`conventions/codyssey.json`](conventions/codyssey.json)으로 만들었습니다. 저장소 루트에 `.ai-gitgen.json`으로 두면 자동으로 적용되고, `--convention 경로`로 지정할 수도 있습니다. 설정 파일에서 바꿀 수 있는 것은 아래와 같습니다.
- type 목록과 형식, 스코프 사용 여부
- 제목 길이(최대 72 / 80 을 넘게는 못 함)
- 본문 불릿 개수
- PR 추가 섹션
- 문체
- 실제 커밋 예시(few-shot)
- 안전 모드 정책

같은 변경으로 컨벤션 적용 전과 후의 결과를 비교한 기록은 [docs/run-examples.md §4](docs/run-examples.md#4-컨벤션-적용-전후-보너스-커밋pr-템플릿-커스터마이징)에 있습니다.

## 12. 실제 저장소에 적용한 PR (보너스)

<!-- PR:START -->
이 도구로 **2-1 미션 저장소(codyssey-budget-app)** 에 실제 기능을 하나 더하고, 커밋 메시지와 PR 을 만들었습니다.

- **PR**: [ignim-H/codyssey-budget-app#1 — Feat: 월별 요약에 전월 대비 지출 증감 계산 및 표시 추가](https://github.com/ignim-H/codyssey-budget-app/pull/1) (`feature/summary-prev-month` → `main`, 열어 둠)
- **커밋**: `0a37670` Feat: 월별 요약에 전월 대비 지출 증감 표시 추가 (7개 파일, 테스트 77개 통과)
- 두 초안 모두 저장소 컨벤션(`conventions/codyssey.json`)을 적용해 만들었고, **AI 초안 → 사람 검토 → 최종본** 순서로 썼습니다.

| | AI 초안 | 검토하며 고친 점 |
| --- | --- | --- |
| 커밋 제목 | `Feat: 월별 요약에 전월 대비 지출 증감 표시 추가` | 그대로 사용 (형식·길이 통과) |
| 커밋 본문 | "models.py, services.py 에서 계산" 처럼 파일 이름 위주 | **동작 기준**으로 고침: 파일을 한 번 읽는 흐름에서 앞 달도 집계, 앞 달 기록 없음·0원일 때의 처리, 1월→전년 12월 테스트 |
| PR 본문 `## Checklist` | **비어 있었음** (검증을 통과함) | 직접 채움. 그리고 **검증 규칙의 빈틈**으로 보고 도구를 고침 (아래) |
| PR 본문 `## How to Test` | `summary --month YYYY-MM` 한 줄 | 실제 명령과 기대 출력 3개(단위 테스트 77개, 증가한 달, 앞 달 기록 없는 달) |

**적용하면서 찾아서 고친 것 2가지**:
1. 첫 커밋 초안 요청이 `HTTP 503 UNAVAILABLE` (model is currently experiencing high demand)로 실패했다. 몇 분 뒤 다시 실행하니 성공했다.
   → 429/503 이면 5초·15초 뒤 **최대 2번** 같은 요청을 다시 보내도록 고쳤다 (`gitgen/llm.py`, 테스트 3개 추가).
2. 컨벤션의 추가 섹션 `## Checklist`가 빈 채로 "규칙 위반 0건"이 나왔다.
   → 추가 섹션도 필수 섹션처럼 검사하고, 비면 재생성 → 그래도 비면 "(검토 필요)"를 넣도록 고쳤다 (`gitgen/validate.py`, 테스트 2개 추가).

초안 원문, 최종본, 실행 화면 전체는 [docs/bonus-pr.md](docs/bonus-pr.md)에 있습니다.
<!-- PR:END -->

## 13. 구조와 테스트

```text
main.py                 python main.py commit|pr
gitgen/
  cli.py                옵션 해석과 전체 흐름(수집 → 안전 → 프롬프트 → 호출 → 검증 → 출력)
  gitinfo.py            git status / git diff 수집, 루트 확인
  safety.py             안전 모드(민감 파일 제외, 정규식 마스킹, 전송 한도)
  prompts.py            system / user 프롬프트, JSON 스키마, 재생성 지시
  llm.py                Gemini REST 호출, 호출 수·토큰 집계, HTTP 오류별 원인·힌트
  validate.py           규칙 검사(길이·형식·섹션)와 후처리
  render.py             구분선으로 나눈 터미널 출력, git commit -F 용 텍스트
  config.py             기본값, .ai-gitgen.json 컨벤션 읽기
  errors.py             오류 종류와 종료 코드
conventions/codyssey.json   이전 미션 저장소에서 뽑은 팀 컨벤션
scripts/demo.py         실제 API 로 실행 기록 만들기 → docs/run-examples.md
tests/                  가짜 Gemini 서버 + 임시 Git 저장소로 끝까지 실행하는 테스트
```

```bash
python -m unittest discover -s tests -v     # 진짜 API 를 부르지 않음 (가짜 서버)
```

<!-- TESTS:START -->
**41개 테스트 통과** (33.084초) · Python 3.10.4 · Windows 10.0.22631 · 결과 원문: [docs/test_result.log](docs/test_result.log)  
개발 중 Python 3.10 과 3.13 에서도 같은 테스트 통과, `mypy --strict` 통과.
<!-- TESTS:END -->

테스트는 **진짜 키와 네트워크 없이** 돌아갑니다. 테스트 안에서 HTTP 서버를 띄워 Gemini 응답을 흉내 냅니다. 이 가짜 서버로 아래를 확인합니다.
- 키가 URL이 아닌 헤더로만 가는지
- 옵션(model, temperature, max_tokens)이 실제 요청 본문에 반영되는지
- 형식 위반 시 재생성 요청에 이전 답과 위반 내용이 붙는지
- 400, 403, 404, 429, 503, 타임아웃, 네트워크 오류마다 원인과 힌트가 나오는지
- 503 이 오면 2번까지만 다시 보내고 성공하면 이어 가는지, 404 같은 다른 오류는 다시 보내지 않는지
- 컨벤션의 추가 섹션(Checklist)이 비면 재생성하는지
