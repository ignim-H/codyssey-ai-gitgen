# ai-gitgen: 고친 코드 설명을 AI 가 대신 써 주는 도우미

`git status`와 `git diff`를 읽어서 AI(Google Gemini API)가 **변경 요약, 커밋 메시지, PR 제목·본문 초안**을 만들어 주는 터미널 CLI입니다.

- 외부 라이브러리 없이 Python 3.10 이상의 표준 라이브러리만으로 동작합니다. HTTP 호출은 `urllib`을 씁니다.
- 한 번 실행으로 끝까지 진행합니다: **Git 수집 → 안전 처리(마스킹·전송 한도) → AI 호출 → 형식 검증·다듬기 → 출력**.
- AI 결과는 그대로 믿지 않습니다. 길이와 템플릿 규칙을 코드로 검사하고, 어기면 **딱 1번만** 다시 생성합니다. 그래도 어기면 후처리로 맞춥니다.
- 자동으로 `git commit`, `git push`, PR 생성까지 하지 않습니다. **초안 출력까지만** 하고, 적용은 사람이 검토한 뒤에 합니다.

> 실제 API 로 실행한 출력 원문은 [docs/run-examples.md](docs/run-examples.md)에 있습니다.

## 한눈에 보기 — 요구 사항별 명령 · 핵심 출력 · 코드 위치

| 요구 사항 | 명령 | 핵심 출력 (실제) | 처리 코드 | 전체 기록 |
| --- | --- | --- | --- | --- |
| 커밋 메시지 초안 | `python main.py commit --why "…"` | `[DONE] 커밋 메시지 생성 완료 - API 호출 1회` → `fix: 구두점 제외 단어 계수 및 상위 빈도 단어 추출 기능 추가` + 불릿 3개 | [cli.run](gitgen/cli.py#L94) | [§4](#4-출력-예시) |
| PR 제목·본문 초안 | `python main.py pr --base main` | `feat: 상위 빈도 단어 출력 개수 제한 기능 추가` / `## Why` 1 · `## What` 3 · `## How to Test` 1 | [render.pr_body](gitgen/render.py#L17) | [§4](#4-출력-예시) |
| 키 없음 | `python main.py commit` (AI_API_KEY 없음) | `[ERROR] AI_API_KEY 환경변수가 설정되지 않았습니다.` + `[HINT] …` → 종료 코드 **4** | [llm.read_api_key](gitgen/llm.py#L30) (요청 전 [cli.py#L142](gitgen/cli.py#L142)에서 호출) | [run-examples §1](docs/run-examples.md#api-키-환경변수가-없을-때) |
| 변경 없음 | `python main.py commit` (변경 없음) | `[INFO] 변경 사항이 없습니다. 커밋 메시지를 생성하지 않고 종료합니다.` → 종료 코드 **0**, AI 호출 0회 | 판정 [gitinfo.collect_for_commit](gitgen/gitinfo.py#L91) → 종료 [cli.py#L113](gitgen/cli.py#L113) | [run-examples §1](docs/run-examples.md#변경-사항이-없을-때) |
| 루트가 아님 | 하위 폴더에서 실행 | `프로젝트 루트가 아닌 하위 폴더에서 실행했습니다` → 종료 코드 **3** | [gitinfo.ensure_repo_root](gitgen/gitinfo.py#L53) | (테스트) |
| PR 템플릿 섹션 | `pr` | `## Why` / `## What` / `## How to Test` (+ 컨벤션의 `## Checklist`) 각 불릿 1개 이상 | 검사 [validate.problems](gitgen/validate.py#L63) · 조립 [render.pr_body](gitgen/render.py#L17) | [§8](#8-출력-검증과-다듬기) |
| temperature · max_tokens | `-temperature 0.0` / `1.5`, `-max-tokens 64` | 같은 제목·표현만 다름 / `finishReason=MAX_TOKENS` 잘림 → 종료 5 | [llm.build_body](gitgen/llm.py#L69) | [§6](#6-파라미터가-결과에-주는-영향) |
| 서버 과부하 | (실제 발생) | `HTTP 503 UNAVAILABLE` → 5초·15초 뒤 최대 2번 재시도 | [llm.generate](gitgen/llm.py#L102) | [docs/bonus-pr.md](docs/bonus-pr.md) |
| 안전 모드 | `commit --dry-run --show-prompt` | `[SAFE] 안전 모드 ON: 마스킹 4건 …, 민감 파일 제외 1개 (.env)` | [safety.apply](gitgen/safety.py#L116) | [§9](#9-민감정보와-안전-모드) |

**모듈별 역할 (Git 수집 ↔ AI 호출 분리)**

| 모듈 | 하는 일 | AI 필요? |
| --- | --- | --- |
| [`gitinfo.py`](gitgen/gitinfo.py) | 루트 확인, `git status` / `git diff` 수집, 변경 없음 판정 | 아니오 |
| [`safety.py`](gitgen/safety.py) | 민감 파일 제외, 마스킹, 전송 한도 | 아니오 |
| [`prompts.py`](gitgen/prompts.py) | **보낼 글** 만들기: system(규칙)·user(맥락+diff)·JSON 스키마·재생성 지시 | 아니오 |
| [`llm.py`](gitgen/llm.py) | Gemini REST 호출, 토큰·호출 수 집계, HTTP 오류별 원인·힌트, 과부하 재시도 | **예 (유일)** |
| [`validate.py`](gitgen/validate.py) | AI 응답(JSON) 검사와 후처리 | 아니오 |
| [`render.py`](gitgen/render.py) | **받은 내용** 조립: 커밋 텍스트, `## Why` 같은 PR 헤더, 구분선 출력 | 아니오 |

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
14. [팀에 적용한다면: 먼저 개선할 기능과 우선순위](#14-팀에-적용한다면-먼저-개선할-기능과-우선순위)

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

설치 직후 가장 짧은 실행 예 (프로젝트 루트에서, 키 설정 후). `scripts/demo.py`가 만든 예제 저장소(wordcount)에서 실제로 나온 출력이며, 몇 줄은 `...`로 줄였습니다. 전체는 [§4](#4-출력-예시)에 있습니다.

```text
~/my-project $ git add wordcount.py test_wordcount.py
~/my-project $ python ~/codyssey-ai-gitgen/main.py commit
[INFO] Git status 수집 완료: 2개 파일 변경 감지 (staged)
[INFO] Git diff 수집 완료: 59줄
[SAFE] 안전 모드 ON: 마스킹 0건, 민감 파일 제외 0개, diff 59줄 → 59줄 전송
[DONE] 커밋 메시지 생성 완료 - API 호출 1회, 모델 gemini-3.5-flash-lite, 입력 1058 / 출력 203 토큰, 1.4초
--- Commit Message -----------------------------------------
fix: 구두점 제외 단어 계수 및 상위 빈도 단어 추출 기능 추가
...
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

# Windows 명령 프롬프트 cmd (현재 창에서만, 따옴표 없이)
set AI_API_KEY=발급받은_키

# fish 셸
set -x AI_API_KEY "발급받은_키"

# macOS / Linux 에서 화면·기록에 남기지 않고 입력 (bash·zsh)
read -rs AI_API_KEY && export AI_API_KEY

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

| 옵션 | 기본값 | 설명 | 실행 예시 (기록) |
| --- | --- | --- | --- |
| `--model` / `-model` | `gemini-3.5-flash-lite` (환경변수 `AI_MODEL`로도 지정) | 사용할 모델. 처음엔 `gemini-2.5-flash` 였지만 2026-12 기준 신규 사용자에게 404 라서 바꿈 | `-model gemini-no-such-model` → 404 원인·힌트 ([run-examples §2](docs/run-examples.md#없는-모델-이름)) |
| `--temperature` / `-temperature` | `0.3` | 0~2. 낮을수록 같은 입력에 같은 결과 | `-temperature 0.0` / `1.5` 비교 — 목적: 재현성 vs 표현 다양성 확인 ([§6 표](#6-파라미터가-결과에-주는-영향)) |
| `--max-tokens` / `-max-tokens` | commit `1024`, pr `2048` | 출력 토큰 상한 (64~8192) | `-max-tokens 64` → 잘림 오류 — 목적: 상한이 작을 때의 동작 확인 ([run-examples §2](docs/run-examples.md#max_tokens-를-너무-작게-64)) |
| `--why` | - | 변경 이유(사람만 아는 맥락) | 커밋 예시의 `--why "구두점이 붙은 단어를…"` ([§4](#4-출력-예시)) |
| `--lang` | `ko` | 결과 언어 `ko` / `en` | — |
| `--base` (pr) | `main` | 비교 기준 브랜치 | `pr --base main` ([§4](#4-출력-예시)) |
| `--include-untracked` (commit) | 꺼짐 | 추적하지 않는 새 파일의 내용도 포함 | — |
| `--safe-mode` / `--no-safe-mode` | **켜짐** | 민감정보 마스킹 + 전송 한도 | ON/OFF 전송 내용 비교 — 목적: 무엇이 밖으로 나가는지 확인 ([run-examples §3](docs/run-examples.md#3-안전-모드-on--off-보너스-안전-모드-고도화)) |
| `--max-files`, `--max-lines` | `10`, `200` | 안전 모드의 전송 한도 | budget-app PR: diff 1407줄 → 201줄 ([docs/bonus-pr.md](docs/bonus-pr.md)) |
| `--max-calls` | `2` | 1회 실행의 최대 API 호출 수 (생성 1 + 재생성 1) | 형식 위반 → 재생성 (테스트) |
| `--no-retry` | - | 재생성 없이 호출 1회로 고정 (형식 위반은 후처리) | temperature 비교에 사용 ([run-examples §2](docs/run-examples.md#2-파라미터에-따른-차이-같은-변경-같은-프롬프트)) |
| `--timeout` | `60` | 응답 대기 초 | — (테스트: 3초 무응답) |
| `--convention`, `--no-convention` | 루트의 `.ai-gitgen.json` | 팀 컨벤션 파일 | 적용 전/후 비교 ([run-examples §4](docs/run-examples.md#4-컨벤션-적용-전후-보너스-커밋pr-템플릿-커스터마이징)) |
| `--dry-run`, `--show-prompt` | - | 호출 없이 / 프롬프트 전체 출력 | 안전 모드 비교에 사용 (호출 0회) |
| `--save PATH` | - | 결과를 파일로 저장 | `--save commit_draft.txt` → `git commit -F` ([docs/bonus-pr.md](docs/bonus-pr.md)) |

**변경 판정 기준**: `commit`은 스테이징된 변경(`git diff --cached`)이 있으면 그것만, 없으면 작업 폴더 변경(`git diff`)을 씁니다. 추적하지 않는 새 파일은 이름만 보내고 내용은 `--include-untracked`일 때만 보냅니다. `pr`은 `git diff <base>...HEAD`(커밋된 것만)입니다. 파일 목록과 diff가 **둘 다 비면** "변경 사항이 없습니다"를 출력하고 종료 코드 0으로 끝냅니다(AI 호출 0회).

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

**긴 PR 예시** (실제 저장소 적용 — codyssey-budget-app, 7개 파일·diff 1407줄, 팀 컨벤션 적용). 화면 원문 그대로입니다. 이때는 `## Checklist`가 빈 채로 통과했고, 이 사례를 보고 검증을 고쳤습니다([§12](#12-실제-저장소에-적용한-pr-보너스)).

````text
$ python main.py pr --base main --convention conventions/codyssey.json --save pr_draft.md
[INFO] 현재 브랜치: feature/summary-prev-month (기준: main)
[INFO] Git status 수집 완료: 7개 파일 변경 감지 (branch:main...HEAD)
[INFO] Git diff 수집 완료: 1407줄
[SAFE] 안전 모드 ON: 마스킹 0건, 민감 파일 제외 0개, diff 1407줄 → 201줄 전송
[INFO] 컨벤션: 코디세이 미션 저장소 컨벤션 [~\Documents\codyssey-ai-gitgen\conventions\codyssey.json]
[INFO] AI API 요청 중... (model=gemini-3.5-flash-lite, temperature=0.3, max_tokens=2048)
[INFO] AI API 호출 1회째 응답 (finishReason=STOP) - 규칙 위반 0건
[DONE] PR 초안 생성 완료 - API 호출 1회, 모델 gemini-3.5-flash-lite, 입력 3946 / 출력 277 토큰, 1.7초

============================================================
 변경 요약
============================================================
- 월별 요약 결과에 전월 대비 지출 증감 및 증감률 표시 기능 추가
- MonthlySummary 모델에 관련 프로퍼티 추가 및 LedgerService 집계 로직 확장

--- PR Title -----------------------------------------------
Feat: 월별 요약에 전월 대비 지출 증감 계산 및 표시 추가

--- PR Body ------------------------------------------------
## Why
- 사용자가 지난달과 비교하여 지출이 얼마나 늘었거나 줄었는지 쉽게 파악할 수 있도록 하기 위함

## What
- budget_app/models.py에 전월 대비 증감을 계산하는 expense_change와 expense_change_pct 프로퍼티 추가
- budget_app/services.py의 LedgerService.summarize에 전월 데이터 집계 로직 추가
- budget_app/formatting.py의 summary_lines에 전월 대비 증감 출력 포맷 추가
- README.md 및 docs/demo.md 문서 내용 업데이트

## How to Test
- python -m budget_app summary --month YYYY-MM --top N 명령 실행 후 전월 대비 지출 증감 문구 확인

## Checklist
------------------------------------------------------------

[검증] PR 제목 35자 (최대 80) ✓ / ## Why 불릿 1개 ✓ / ## What 불릿 4개 ✓ / ## How to Test 불릿 1개 ✓
[INFO] ~/Documents/gitgen-kit/bonus/out/pr_draft.md 에 저장했습니다 → 검토 후 PR 작성 화면에 붙여 넣기
````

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

**왜 단계를 나눴나**: Git 수집(`gitinfo`)과 안전 처리(`safety`)는 AI 없이 동작해 **키 없이 테스트**할 수 있고, 무엇이 밖으로 나가는지 `--dry-run`으로 미리 볼 수 있습니다. AI 호출(`llm`)은 한 파일에 모여 있어 **모델·서비스를 바꿀 때 여기만** 고치면 됩니다. 검증(`validate`)은 모델과 상관없이 같은 규칙을 지킵니다.

| 실패 | 알아내는 방법 | 사용자에게 보여 주는 것 | 실제 출력 예 |
| --- | --- | --- | --- |
| 키 없음 | 환경변수 확인 (요청 전) | 설정 방법 (종료 4) | `[ERROR] AI_API_KEY 환경변수가 설정되지 않았습니다.` ([run-examples §1](docs/run-examples.md#api-키-환경변수가-없을-때)) |
| 400 `API key not valid` | HTTP 400 + 메시지 | 키 확인, 노출 시 폐기·재발급 | (테스트) `API 키가 올바르지 않습니다` |
| 401 / 403 | 상태 코드 | 인증 실패 / 권한·지역 문제 | (테스트) `권한 문제` |
| 404 | 상태 코드 | 모델 이름 확인 | `[ERROR] AI API 오류 HTTP 404 NOT_FOUND: models/gemini-no-such-model is not found…` ([run-examples §2](docs/run-examples.md#없는-모델-이름)) |
| 429 / 503 | 상태 코드 (`RESOURCE_EXHAUSTED` / `UNAVAILABLE`) | **5초, 15초 뒤 같은 요청을 최대 2번 자동으로 다시 보냄** (`[WARN]` 표시). 그래도 실패하면 원인·힌트와 함께 종료 5 | `[ERROR] AI API 오류 HTTP 503 UNAVAILABLE: This model is currently experiencing high demand…` (실제 PR 적용 중, [docs/bonus-pr.md](docs/bonus-pr.md#1-기능-추가--커밋-메시지-초안-첫-시도-서버-과부하로-실패)) |
| 500 | 상태 코드 | 서버 내부 문제, 잠시 뒤 다시 실행 (자동 재시도 안 함) | (테스트) |
| 네트워크 끊김 | `URLError` | 인터넷·프록시 확인 | (테스트) `AI API 서버에 연결하지 못했습니다` |
| 타임아웃 | `socket.timeout` | `--timeout` 늘리기 | (테스트) `응답이 없어 중단했습니다 (타임아웃)` |
| 안전 정책 차단 | `promptFeedback.blockReason` | 입력 내용 확인 | — |
| 출력이 잘림 | `finishReason=MAX_TOKENS` | `--max-tokens` 늘리기 (재생성하지 않음: 같은 한도면 또 잘림) | `[ERROR] 출력 토큰 한도(max_tokens=64)에 걸려 응답이 중간에 잘렸습니다` ([run-examples §2](docs/run-examples.md#max_tokens-를-너무-작게-64)) |
| 형식 위반 | 코드 검증 | 1회 재생성 → 후처리 + `[다듬음]` 표시 | (테스트) `형식 규칙 위반: … → 1회 재생성` |

## 6. 파라미터가 결과에 주는 영향

| 파라미터 | 하는 일 | 이 도구에서 고른 값과 이유 |
| --- | --- | --- |
| `temperature` | 다음 단어를 고를 때 얼마나 "모험" 하는지. 0이면 가장 그럴듯한 단어만 골라 매번 거의 같은 결과, 높을수록 표현이 다양해지지만 규칙을 어기거나 없는 내용을 지어낼 가능성도 커짐 | **0.3**: 커밋 메시지는 사실 전달이 목적이라 낮게. 0은 표현이 너무 딱딱해서 약간만 올림. **실제 비교**: 0.0과 1.5 모두 제목 `refactor: top_words 함수에서 한 글자 단어 제외`로 같았고 불릿 표현만 달랐음 (아래 표) |
| `max_tokens` (`maxOutputTokens`) | 출력 길이의 상한. 길이를 "맞춰" 주지는 않고 넘으면 **잘라 버림** | commit 1024 / pr 2048: JSON 이 끝까지 나올 만큼 넉넉히. 길이 규칙(50자, 80자)은 프롬프트와 검증으로 지킨다. **commit 과 pr 이 다른 이유**: PR 은 제목 + 섹션 3~4개라 본문이 커밋보다 길어 2배로 둠 (실측 커밋 133~229, PR 225~277 토큰) |
| `model` | 품질·속도·무료 한도가 모델마다 다름 | Flash 계열: 짧은 글쓰기에 충분하고 빠르며 무료 한도가 넉넉함 |
| `responseMimeType` + `responseSchema` | JSON 형식으로만 답하게 강제 | 섹션 누락을 코드가 바로 잡아낼 수 있음 |
| `thinkingConfig` | 모델의 "생각" 토큰 | 3.x Flash-Lite 는 `thinkingLevel: minimal`, 2.5 Flash 는 `thinkingBudget: 0`. 생각 토큰도 `maxOutputTokens` 를 써서 본문이 잘리는 문제 방지 |

**같은 변경·같은 프롬프트로 실제 비교** ([run-examples §2](docs/run-examples.md#2-파라미터에-따른-차이-같은-변경-같은-프롬프트)):

| 설정 | 제목 | 본문 불릿 | 출력 토큰 | 결과 |
| --- | --- | --- | --- | --- |
| `temperature 0.0` | `refactor: top_words 함수에서 한 글자 단어 제외` | 2개: "조건문 추가", "독스트링에 … 반영" | 133 | 정상 |
| `temperature 1.5` | (같음) | 2개: "길이가 2 미만인 경우를 제외하도록 조건 추가", "docstring 을 … 갱신" | 141 | 정상, 표현만 조금 다름 |
| `max_tokens 64` | — | — | 64에서 멈춤 | `finishReason=MAX_TOKENS` → 잘림 오류 (종료 5) |

> **한 줄 요약**: 짧고 사실 위주인 커밋 메시지는 temperature 를 올려도 **표현만** 조금 바뀌었다. 규칙을 지키는 안정성은 낮은 값이 유리해서 기본을 0.3 으로 두었다.

**max_tokens 기본값의 근거**: 실제 실행에서 커밋 메시지 출력은 133~229 토큰, PR 초안은 225~277 토큰이었다. 64로 줄이면 JSON 이 잘렸다. 그래서 commit 은 최대치의 약 4배인 **1024**, 본문이 더 긴 PR 은 **2048**로 여유를 두었다. 상한일 뿐이라 실제로 쓴 만큼만 과금된다.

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

**프롬프트에 넣는 입력과 그 목적**

| 입력 | 예 (실제 실행 기록) | 목적 | 주로 반영되는 출력 |
| --- | --- | --- | --- |
| 브랜치 이름 | `feature/top-words-limit` | 작업 의도 힌트 (기능인지 수정인지) | `type` 선택, PR `## Why` |
| `git status` 파일 목록 (추가/수정/삭제) | `- settings.py (추가)` (안전 모드 비교 기록) | 새로 생긴 것과 바뀐 것을 구분해 type 고르기 | 제목의 `type`(추가=feat), 본문의 파일 이름 |
| `git diff --stat` | `settings.py \| 6 ++++++` (같은 기록) | 변경 규모와 중심 파일 파악 | 요약·불릿의 중심 파일 |
| `git diff` 본문 (마스킹·한도 적용) | 실제 바뀐 줄 | **사실의 근거**. diff 에 없는 말은 쓰지 않게 | 모든 불릿의 내용(사실) |
| `--why` | "구두점이 붙은 단어를 따로 세는 버그가 있었고…" | diff 로는 알 수 없는 **이유** → 본문·Why 품질 | 커밋 본문의 이유, PR `## Why` |
| 컨벤션 | `Feat:` 대문자, 한국어 명사형, Checklist | 팀 형식과 문체 | 제목 형식·문체, `## Checklist` |

**AI 가 내는 JSON 과 화면 출력의 관계** — 형식(제목 줄, `## Why` 같은 헤더)은 코드가 조립하고, AI 는 내용만 채웁니다.

| AI 응답 JSON 필드 | 화면·저장 파일에서 | 예 (실제) |
| --- | --- | --- |
| `summary[]` | `변경 요약` 아래 `- ` 불릿 | "정규식을 이용해 구두점을 제외한 단어 개수를 세도록…" |
| `title` | 커밋 첫 줄 / `--- PR Title ---` | `fix: 구두점 제외 단어 계수 및 상위 빈도 단어 추출 기능 추가` |
| `body[]` (commit) | 빈 줄 다음 `- ` 불릿 | "wordcount.py에서 정규식 패턴을 적용하여…" |
| `why[]` / `what[]` / `how_to_test[]` (pr) | `## Why` / `## What` / `## How to Test` 아래 불릿 | "wordcount.py에서 sys.argv를 통해…" |
| `extra[]` (컨벤션에 추가 섹션이 있을 때) | `## Checklist` 아래 불릿 | budget-app PR 최종본의 체크 항목 |

## 8. 출력 검증과 다듬기

길이·불릿·섹션 규칙을 한 표에 모았습니다 (기준값은 컨벤션 파일로 바꿀 수 있음, 단 72/80자 상한은 넘길 수 없음).

| 규칙 | 기준 | 어기면 |
| --- | --- | --- |
| 커밋 제목 | 50자 권장, **최대 72자**, `type: 요약` 형식, 끝에 마침표 없음 | 72자 초과·형식 위반 → 재생성 → 단어 단위로 자르기 / `chore:` 붙이고 `[다듬음]` 표시. 50~72자는 경고만 |
| 커밋 본문 | 불릿 1~4개, 파일·모듈 이름 언급 | 재생성 → 개수 맞춤 |
| PR 제목 | **최대 80자**, 1줄 | 재생성 → 자르기 |
| PR 본문 | `## Why`, `## What`, `## How to Test` 필수, 각 1개 이상 불릿. 컨벤션에 추가 섹션(예: `## Checklist`)이 있으면 그 섹션도 1개 이상 | 재생성 → 빈 섹션에 "(검토 필요: 직접 채워 주세요)" |

**PR 본문 형식 — 필수 섹션과 추가 섹션** (컨벤션에 `extra_sections: ["Checklist"]`가 있을 때):

```markdown
## Why            ← 필수, 불릿 1개 이상
- …
## What           ← 필수
- …
## How to Test    ← 필수
- …
## Checklist      ← 컨벤션의 추가 섹션. 있으면 이것도 1개 이상 (budget-app PR 이후 추가한 규칙)
- [x] …
```

**위반 종류별: 재생성하나? 그래도 남으면?** (검사 [validate.problems](gitgen/validate.py#L63), 후처리 [validate.polish](gitgen/validate.py#L99))

| 위반 | 구분 | 1회 재생성 | 재생성 뒤에도 남으면 |
| --- | --- | --- | --- |
| 커밋 제목 72자 초과 | 오류 | 예 | 단어 단위로 72자 안에서 자르기 + `[다듬음]` |
| 커밋 제목이 `type: 요약` 형식 아님 | 오류 | 예 | 앞에 `chore:`(컨벤션에 없으면 마지막 type) 붙이기 + `[다듬음]` |
| 커밋 본문 불릿이 범위보다 많음 | 오류 | 예 | 앞에서부터 상한 개수만 남김 |
| 커밋 본문 불릿 0개 | 오류 | 예 | "(검토 필요: 핵심 변경 사항을 직접 적어 주세요)" |
| PR 제목 80자 초과 | 오류 | 예 | 80자 안에서 자르기 |
| PR 필수 섹션(Why/What/How to Test)·추가 섹션(Checklist) 비어 있음 | 오류 | 예 | "(검토 필요: 직접 채워 주세요)" |
| 제목 비어 있음 | 오류 | 예 | 채우지 않음 — JSON 스키마에서 `title`이 필수라 드묾. 사람이 확인 |
| 응답이 JSON 이 아님 | 오류 | 예 | 멈춤: "AI 응답을 JSON 으로 해석하지 못했습니다" (종료 5) |
| 커밋 제목 50~72자 | 경고 | 아니오 | 표시만 (`△ 권장 초과`) |
| 변경 요약 비어 있음 | 경고 | 아니오 | 표시만 |
| 출력이 잘림 (`finishReason=MAX_TOKENS`) | 중단 | **아니오** (같은 한도면 또 잘림) | 멈추고 `--max-tokens` 늘리기 안내 (종료 5) |

**형식 위반 사례와 결과**

| 사례 | 어디서 | 결과 |
| --- | --- | --- |
| `## How to Test` 불릿 없음 | 테스트 | `'How to Test' 섹션에 불릿이 없음` → 재생성 → 2번째 응답 사용 |
| 커밋 제목 81자, type 없음, 본문 0개 | 테스트 | 72자로 자르고 `chore:` 붙임, 검토 필요 불릿 + `[다듬음]` |
| `## Checklist` 비어 있음 | **실제** (budget-app PR) | 처음엔 통과 → 규칙 보완 후 재생성 대상 (테스트 2개) |
| 출력 64토큰에서 잘림 | **실제** (`-max-tokens 64`) | 재생성 없이 멈춤 + 힌트 (종료 5) |

검증하는 이유는 이렇습니다.
- AI 결과는 확률적이라 **대부분 맞지만 가끔 어깁니다.** 커밋 제목은 `git log --oneline`, GitHub 목록, 메일 제목에서 72자 정도에서 잘립니다. PR 템플릿 섹션이 빠지면 리뷰어가 테스트 방법을 찾을 수 없습니다.
- 그래서 **"규칙은 코드가 보장"** 하고, AI 는 내용만 채우게 했습니다.
- 출력 맨 아래 `[검증]` 줄에서 사람이 한눈에 확인할 수 있습니다.

## 9. 민감정보와 안전 모드

`git diff`에는 실수로 넣은 API 키, 비밀번호, 이메일 같은 개인정보가 섞일 수 있습니다. 그래서 **안전 모드를 기본으로 켜 두었습니다**(`--no-safe-mode`로만 끌 수 있음).

**민감정보 유형별 처리 (요약)**

| 유형 | 예 | 처리 | 전송되는 모습 |
| --- | --- | --- | --- |
| 비밀 파일 | `.env`, `*.pem`, `id_rsa`, `credentials.json` | 파일 내용 통째로 제외 | `(민감할 수 있는 파일이라 내용은 보내지 않음)` |
| 서비스 키·토큰 | Google `AIza…`, AWS `AKIA…`, OpenAI `sk-…`, GitHub `ghp_…`, Slack `xox…`, JWT | 값 마스킹 | `[MASKED:google_api_key]` |
| 개인 키 블록 | `-----BEGIN … PRIVATE KEY-----` | 블록 전체 마스킹 | `[MASKED:private_key]` |
| 비밀번호 등 대입문 | `db_password = "…"`, `token: …` | 변수 이름은 두고 값만 | `db_password = "[MASKED]"` |
| 개인정보 | 이메일, 휴대폰 번호, 주민등록번호 | 값 마스킹 | `[MASKED:email]`, `[MASKED:phone_kr]` |
| 너무 큰 변경 | 11번째 파일, 201번째 줄부터 | 잘라내고 몇 개를 뺐는지 표시 | `... (전송 한도 200줄을 넘어 N줄 생략)` |

| 정책 | 기준 (숫자) | 설정으로 바꾸기 |
| --- | --- | --- |
| 민감 파일은 내용 통째로 제외 | `.env*`, `*.pem`, `*.key`, `id_rsa*`, `id_ed25519*`, `*.p12`, `*.pfx`, `credentials*`, `*secret*` | `safe_mode.extra_exclude` |
| 정규식 마스킹 | Google/AWS/OpenAI/GitHub/Slack 키, JWT, 개인키 블록, `password=`·`token:` 같은 대입문(변수 이름은 남기고 값만 가림), 이메일, 휴대폰 번호, 주민등록번호 | `safe_mode.extra_patterns` (이름: 정규식), `safe_mode.disable_patterns` |
| 전송 한도 | **최대 10개 파일, 최대 200줄** (넘으면 잘라내고 몇 줄을 뺐는지 표시) | `safe_mode.max_files`, `max_lines` 또는 `--max-files`, `--max-lines` |

```text
[SAFE] 안전 모드 ON: 마스킹 4건 (email 1, google_api_key 1, phone_kr 1, secret_assignment 1), 민감 파일 제외 1개 (.env), diff 17줄 → 12줄 전송
```

**거르는 기준과 예외** (무엇이 걸리고 무엇이 안 걸리나)

| 기준 | 걸리는 것 | 걸리지 않는 것 (예외) | 바꾸는 법 |
| --- | --- | --- | --- |
| 민감 파일 | **파일 이름**이 위 패턴과 맞는 파일 → 내용 대신 "(민감할 수 있는 파일이라 내용은 보내지 않음)" | 이름이 평범한 파일 안의 비밀값 → 아래 정규식이 담당 | `extra_exclude`로 패턴 추가 |
| 정규식 | 알려진 **형식**의 값 (예: `AIza…` 30자 이상, `AKIA…` 16자, `password=…` 4자 이상) | 형식이 없는 비밀(짧은 값, 사내 고유 토큰), 3자 이하 대입값, 이미 `[MASKED…]`인 값 | `extra_patterns`로 사내 형식 추가 (예: `EMP-\d{5}`) |
| 오탐 끄기 | — | 문서에 일부러 적은 공개 이메일 등 | `disable_patterns: ["email"]` |
| 새 파일 | 추적 안 하는 새 파일은 **이름만** 보냄 | `--include-untracked`를 주면 내용도 보냄 (마스킹은 적용) | 옵션 |
| 전송 한도 | 11번째 파일부터, 201번째 줄부터 잘라냄 (몇 줄·어떤 파일을 뺐는지 표시) | — | `--max-files`, `--max-lines` |
| 전체 끄기 | — | `--no-safe-mode`면 위의 **모든** 처리를 하지 않음 (경고 표시) | 공개해도 되는 diff 일 때만 |

안전 모드 ON/OFF 일 때 **실제로 보내지는 내용**의 비교는 [docs/run-examples.md §3](docs/run-examples.md#3-안전-모드-on--off-보너스-안전-모드-고도화)에 있습니다. 비교에는 가짜 비밀값을 썼고, AI 를 부르지 않는 `--dry-run`으로 비교했습니다. 정규식이 틀린 설정은 실행 전에 오류로 알려 줍니다.

## 10. 비용·요청 횟수와 권장 사용법

- **호출 수 상한**: `commit`과 `pr`은 기본 **1회** 호출합니다. 형식을 어겼을 때만 1회 더 해서 최대 2회입니다(`--max-calls`). 호출 수와 토큰 사용량은 매번 출력합니다.
  - 예: `[DONE] … API 호출 1회, 모델 …, 입력 812 / 출력 143 토큰, 2.1초`
- **무료 등급 한도·과부하**: 분당·일일 요청 수에 한도가 있습니다. 429(한도)나 503(과부하)이 오면 5초·15초 뒤 **최대 2번만** 다시 보냅니다. 실패 응답이라 토큰은 쓰지 않습니다. 그래도 안 되면 멈추고 "잠시 뒤 다시 실행"을 안내합니다. 무한 재시도는 하지 않습니다.
- **입력 토큰 줄이기**: 안전 모드의 200줄 한도가 비용과 품질을 함께 지킵니다. 큰 변경은 커밋을 쪼개는 것이 메시지 품질에도 좋습니다.
- **먼저 `--dry-run`**: 무엇이 전송되는지 보고 나서 실제로 실행하세요.
- **결과는 초안**: 출력 마지막의 안내처럼 검토한 뒤 `git commit -F`로 적용하세요. 도구가 직접 커밋하거나 push 하지 않습니다.

**적용 전 검토 체크리스트** (budget-app PR 에서 실제로 쓴 기준)

| 구분 | 확인할 것 | budget-app PR 에서 실제로 고친 것 |
| --- | --- | --- |
| 정확성 | 불릿마다 diff 에 근거가 있는가? 파일 이름만 나열하지 않고 **동작**을 설명하는가? | 파일 이름 위주 불릿 → "한 번 읽는 흐름에서 앞 달도 집계"로 |
| 정확성 | 돌리지 않은 테스트, 이슈 번호, 성능 수치를 지어내지 않았는가? | — (지어낸 말 없음) |
| 정확성 | 경계 처리·호환성처럼 리뷰어가 물을 내용이 빠지지 않았나? 전송 한도로 잘린 파일은 직접 보충 | 앞 달 기록 없음·0원 처리 추가, 잘려서 못 본 테스트 내용 보충 |
| 보안 | `[MASKED:…]`, 키·토큰·내부 주소·개인정보가 남아 있지 않은가? | — (없음) |
| 문체·형식 | 팀 type·문체와 맞는가? `How to Test`가 따라 할 수 있는 명령인가? 빈 섹션은 없나? | `How to Test` 구체화, 빈 Checklist 채움 |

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

## 14. 팀에 적용한다면: 먼저 개선할 기능과 우선순위

실제 저장소(budget-app)에 적용해 보고, 팀에서 매일 쓸 때 무엇부터 고칠지 정했습니다.

**판단 기준** (각 1~3점):
- **사용성**: 팀원이 덜 손대고, 덜 틀리게 되는가
- **확장성**: 저장소·팀·모델이 늘어도 그대로 쓸 수 있는가
- **위험·비용**: 잘못 동작하면 피해가 큰가, 만드는 데 얼마나 드는가 (점수가 높을수록 위험·비용이 작음)

| 순위 | 개선 기능 | 근거 (실제로 본 것) | 사용성 | 확장성 | 위험·비용 | 합계 | 왜 이 순위 (요약) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ✅ 완료 | 서버 과부하(429/503) 자동 재시도 | budget-app 첫 시도가 503 으로 실패 | 3 | 2 | 3 | 8 | 실제 장애를 바로 막음 |
| ✅ 완료 | 추가 섹션(Checklist)도 검증 | 빈 Checklist 가 "위반 0건"으로 통과 | 3 | 2 | 3 | 8 | 검증 빈틈을 바로 막음 |
| **1** | **큰 diff 의 전송 우선순위** — 코드 > 테스트 > 문서·생성 파일 순으로 200줄을 채우고, 자동 생성 파일(`docs/demo.md` 같은)은 줄여서 보냄 | budget-app diff 1407줄 중 1244줄이 다시 생성한 `docs/demo.md`. 파일 순서대로 200줄에서 잘려 **테스트 파일 내용은 AI 에게 가지 않았다**. AI 는 파일 목록만 보고 "테스트 반영"이라고 썼다 | 3 | 3 | 2 | **8** | **초안의 사실성**에 영향 — AI 가 못 본 내용을 쓰는 문제. 큰 PR 은 흔함, 구현은 정렬 규칙 + 설정 하나 |
| **2** | **Git 훅 연동** (`prepare-commit-msg`) — `git commit`만 치면 초안이 편집기에 미리 들어감 | 지금은 `--save` → `git commit -F` 두 단계. 팀원이 매번 명령을 따로 쳐야 쓰게 된다 | 3 | 2 | 2 | **7** | 쓰는 습관을 만드는 효과가 가장 큼. 다만 PC 마다 설치·키 없을 때 커밋을 막지 않게 주의 |
| **3** | **모델 설정의 명시적 대체 목록** — 기본 모델이 404 면 설정 파일에 적어 둔 다음 모델을 쓰고, 그 사실을 출력에 표시 | `gemini-2.5-flash`가 신규 사용자에게 404 가 되어 기본값을 손으로 바꿔야 했다. 몰래 바꾸지 않되, 팀이 미리 정한 순서는 따르게 | 2 | 3 | 2 | **7** | 모델 교체 장애를 줄임. "몰래 바꾸지 않기" 원칙을 지키는 표시·검증이 필요 |
| 4 | 컨벤션 자동 추출 명령 (`gitgen convention --from-log`) | 이번 컨벤션은 저장소 4곳의 커밋 60여 개를 사람이 분석해 만들었다. 팀마다 반복될 일 | 2 | 3 | 2 | 7 | 팀마다 반복되는 일이지만 한 번 하면 오래 씀 |
| 5 | PR 생성까지 자동화 (GitHub API) | 이번에는 공개 작업이라 사람이 확인한 뒤 따로 만들었다 | 2 | 1 | 1 | 4 | 공개 작업이라 검토 없이 나갈 위험이 크고, "초안까지만" 원칙과 맞지 않음 |

**왜 1번이 먼저인가**: 다른 개선은 "편해지는" 것이지만, 1번은 **초안의 사실성**에 영향을 준다. 큰 변경일수록 AI 가 핵심 코드를 못 본 채 그럴듯한 말을 쓸 수 있다. 실제로 테스트 파일 내용을 못 본 상태에서 "테스트 반영"이라고 썼다. 팀에서 PR 이 커지는 것은 흔하므로 사용성과 확장성 모두 가장 크다. 구현도 `safety.apply`에서 파일 정렬 규칙과 `low_priority` 패턴 설정만 더하면 되어 위험이 작다.

**왜 2·3번이 다음인가**: 2번은 쓰는 습관을 만드는 데 가장 효과가 크다. 하지만 훅은 팀원 PC 마다 설치해야 하고, 키가 없을 때 커밋을 막지 않게 조심해야 한다. 3번은 모델이 바뀔 때마다 생기는 장애를 줄인다. 다만 "몰래 바꾸지 않는다"는 원칙을 지키려면 출력 표시와 설정 검증이 필요하다.

**5번을 뒤로 둔 이유**: 공개 작업(PR)을 자동으로 만들면 검토 없이 나갈 위험이 크다. 이 도구의 원칙(**초안까지만**, 적용은 사람이)과도 맞지 않는다.
