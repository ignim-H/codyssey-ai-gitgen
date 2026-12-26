# 실행 기록 (실제 AI API 호출)

- 생성: 2026-12-26 21:04:50 · Python 3.10.4 · Windows 10
- `python scripts/demo.py` 가 예제 저장소(wordcount)를 만들고 아래 명령을 차례로 실행해, 터미널 출력을 그대로 옮겼다.
- API 키는 환경변수 `AI_API_KEY` 로만 전달했고 출력에는 나오지 않는다.
- 이번 실행의 AI API 호출 수: 약 8회 (dry-run 과 오류 사례는 호출 0회)


## 1. 기본 흐름

### 변경 사항이 없을 때

````text
$ python main.py commit
[INFO] 변경 사항이 없습니다. 커밋 메시지를 생성하지 않고 종료합니다.
(종료 코드 0)
````

### API 키 환경변수가 없을 때

````text
$ python main.py commit   # AI_API_KEY 미설정
[INFO] Git status 수집 완료: 2개 파일 변경 감지 (working)
[INFO] Git diff 수집 완료: 38줄
[INFO] 추적하지 않는 새 파일 1개는 이름만 전달했습니다 (내용까지 보내려면 --include-untracked).
[SAFE] 안전 모드 ON: 마스킹 0건, 민감 파일 제외 0개, diff 38줄 → 38줄 전송
[INFO] 컨벤션: 기본 (Conventional Commits) [내장 기본값]
[ERROR] AI_API_KEY 환경변수가 설정되지 않았습니다.
[HINT] 예) macOS/Linux: export AI_API_KEY="YOUR_KEY"   Windows PowerShell: $env:AI_API_KEY="YOUR_KEY"   (키 값은 코드나 저장소에 넣지 마세요)
(종료 코드 4)
````

### 커밋 메시지 생성 (스테이징된 변경)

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

### PR 제목/본문 생성 (feature 브랜치 → main)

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

## 2. 파라미터에 따른 차이 (같은 변경, 같은 프롬프트)

### temperature 0.0

````text
$ python main.py commit -temperature 0.0 --no-retry
[INFO] Git status 수집 완료: 1개 파일 변경 감지 (working)
[INFO] Git diff 수집 완료: 17줄
[SAFE] 안전 모드 ON: 마스킹 0건, 민감 파일 제외 0개, diff 17줄 → 17줄 전송
[INFO] 컨벤션: 기본 (Conventional Commits) [내장 기본값]
[INFO] AI API 요청 중... (model=gemini-3.5-flash-lite, temperature=0.0, max_tokens=1024)
[INFO] AI API 호출 1회째 응답 (finishReason=STOP) - 규칙 위반 0건
[DONE] 커밋 메시지 생성 완료 - API 호출 1회, 모델 gemini-3.5-flash-lite, 입력 618 / 출력 133 토큰, 1.3초

============================================================
 변경 요약
============================================================
- wordcount.py의 top_words 함수에 한 글자 단어를 제외하는 로직을 추가했습니다.
- 함수 설명 주석을 수정하여 변경된 동작을 명시했습니다.

--- Commit Message -----------------------------------------
refactor: top_words 함수에서 한 글자 단어 제외

- wordcount.py에서 길이 2 미만의 단어는 카운트에서 제외하도록 조건문 추가
- top_words 함수의 독스트링에 한 글자 단어 제외 내용 반영
------------------------------------------------------------

[검증] 제목 35자 (권장 50 / 최대 72) ✓ / 본문 불릿 2개 (1~4) ✓

* AI 초안입니다. 내용이 실제 변경과 맞는지 검토한 뒤 사용하세요.
(종료 코드 0)
````

### temperature 1.5

````text
$ python main.py commit -temperature 1.5 --no-retry
[INFO] Git status 수집 완료: 1개 파일 변경 감지 (working)
[INFO] Git diff 수집 완료: 17줄
[SAFE] 안전 모드 ON: 마스킹 0건, 민감 파일 제외 0개, diff 17줄 → 17줄 전송
[INFO] 컨벤션: 기본 (Conventional Commits) [내장 기본값]
[INFO] AI API 요청 중... (model=gemini-3.5-flash-lite, temperature=1.5, max_tokens=1024)
[INFO] AI API 호출 1회째 응답 (finishReason=STOP) - 규칙 위반 0건
[DONE] 커밋 메시지 생성 완료 - API 호출 1회, 모델 gemini-3.5-flash-lite, 입력 618 / 출력 141 토큰, 1.7초

============================================================
 변경 요약
============================================================
- wordcount.py의 top_words 함수에 한 글자 단어를 제외하는 로직을 추가했습니다.
- 함수 docstring을 수정하여 한 글자 단어 제외 내용을 반영했습니다.

--- Commit Message -----------------------------------------
refactor: top_words 함수에서 한 글자 단어 제외

- wordcount.py의 top_words 함수에서 단어 길이가 2 미만인 경우를 제외하도록 조건 추가
- wordcount.py의 docstring을 한 글자 단어 제외 조건에 맞게 갱신
------------------------------------------------------------

[검증] 제목 35자 (권장 50 / 최대 72) ✓ / 본문 불릿 2개 (1~4) ✓

* AI 초안입니다. 내용이 실제 변경과 맞는지 검토한 뒤 사용하세요.
(종료 코드 0)
````

### max_tokens 를 너무 작게 (64)

출력 토큰 상한이 작으면 JSON 이 중간에 잘린다 → 오류 원인과 해결 힌트를 출력한다.

````text
$ python main.py commit -max-tokens 64 --no-retry
[INFO] Git status 수집 완료: 1개 파일 변경 감지 (working)
[INFO] Git diff 수집 완료: 17줄
[SAFE] 안전 모드 ON: 마스킹 0건, 민감 파일 제외 0개, diff 17줄 → 17줄 전송
[INFO] 컨벤션: 기본 (Conventional Commits) [내장 기본값]
[INFO] AI API 요청 중... (model=gemini-3.5-flash-lite, temperature=0.3, max_tokens=64)
[ERROR] 출력 토큰 한도(max_tokens=64)에 걸려 응답이 중간에 잘렸습니다 (finishReason=MAX_TOKENS).
[HINT] --max-tokens 를 늘려 다시 실행하세요. 예: --max-tokens 1024
(종료 코드 5)
````

### 없는 모델 이름

````text
$ python main.py commit -model gemini-no-such-model
[INFO] Git status 수집 완료: 1개 파일 변경 감지 (working)
[INFO] Git diff 수집 완료: 17줄
[SAFE] 안전 모드 ON: 마스킹 0건, 민감 파일 제외 0개, diff 17줄 → 17줄 전송
[INFO] 컨벤션: 기본 (Conventional Commits) [내장 기본값]
[INFO] AI API 요청 중... (model=gemini-no-such-model, temperature=0.3, max_tokens=1024)
[ERROR] AI API 오류 HTTP 404 NOT_FOUND: models/gemini-no-such-model is not found for API version v1beta, or is not supported for generateContent. Call ModelService.ListModels to see the list of available models and their supported methods.
[HINT] 모델 이름을 찾을 수 없습니다. --model 값을 확인하세요 (예: gemini-3.5-flash-lite).
(종료 코드 5)
````

## 3. 안전 모드 ON / OFF (보너스: 안전 모드 고도화)

가짜 비밀값이 들어간 파일을 추가하고, AI 를 부르지 않는 `--dry-run --show-prompt` 로 **실제로 보내질 내용**을 비교한다.

### 안전 모드 ON (기본값)

````text
$ python main.py commit --dry-run --show-prompt
[INFO] Git status 수집 완료: 2개 파일 변경 감지 (staged)
[INFO] Git diff 수집 완료: 19줄
[INFO] 스테이징된 변경만 사용했습니다 (git add 하지 않은 변경은 이번 커밋에 들어가지 않으므로 제외).
[SAFE] 안전 모드 ON: 마스킹 4건 (email 1, google_api_key 1, phone_kr 1, secret_assignment 1), 민감 파일 제외 1개 (.env), diff 19줄 → 14줄 전송
[INFO] 컨벤션: 기본 (Conventional Commits) [내장 기본값]

============================================================
 [system]
============================================================
작업: 커밋 메시지를 만든다.
- title: 형식 '<type>: <요약>'. type 은 다음 중 하나: feat, fix, docs, refactor, style, test, chore, perf, build, ci.
- title 길이: 50자 이내를 목표로 하고 절대 72자를 넘기지 않는다. 마침표로 끝내지 않는다.
- body: 핵심 변경을 1~4개 불릿으로. 변경된 파일(또는 모듈) 이름을 1~3개 언급한다. 각 불릿은 한 줄.
- summary: 이번 변경을 1~3줄로 요약 (사람이 먼저 읽는 설명).

너는 코드 리뷰 경험이 많은 시니어 개발자다. 주어진 git 변경 사항만 근거로 글을 쓴다.
- 언어: 한국어. 코드 식별자(함수·파일 이름)는 원문 그대로 쓴다.
- 문체: 간결한 서술형. 추측하지 말고 diff 에 있는 사실만 쓴다.
- diff 에 없는 내용(테스트를 실제로 돌렸다는 말, 이슈 번호, 성능 수치 등)은 지어내지 않는다.
- [MASKED:...] 로 가려진 값은 추측하거나 복원하지 않는다.
- 반드시 지정한 JSON 형식으로만 답한다.
============================================================
 [user]
============================================================
## 브랜치
main

## 변경 범위
staged

## 변경된 파일 (git status)
- .env (추가)
- settings.py (추가)

## 변경 통계 (git diff --stat)
 .env        | 1 +
 settings.py | 6 ++++++
 2 files changed, 7 insertions(+)

## diff
```diff
diff --git a/.env b/.env
(민감할 수 있는 파일이라 내용은 보내지 않음)
diff --git a/settings.py b/settings.py
new file mode 100644
index 0000000..5da5d02
--- /dev/null
+++ b/settings.py
@@ -0,0 +1,6 @@
+"""설정 (예제용 가짜 값)."""
+
+GEMINI_KEY = "[MASKED:google_api_key]"
+ADMIN_EMAIL = "[MASKED:email]"
+SUPPORT_PHONE = "[MASKED:phone_kr]"
+db_password = "[MASKED]"
```

[INFO] --dry-run: AI API 를 호출하지 않고 종료합니다 (호출 0회).
(종료 코드 0)
````

### 안전 모드 OFF

````text
$ python main.py commit --dry-run --show-prompt --no-safe-mode
[INFO] Git status 수집 완료: 2개 파일 변경 감지 (staged)
[INFO] Git diff 수집 완료: 19줄
[INFO] 스테이징된 변경만 사용했습니다 (git add 하지 않은 변경은 이번 커밋에 들어가지 않으므로 제외).
[SAFE] 안전 모드 OFF: diff 19줄을 가공 없이 전송합니다. 민감정보가 없는지 직접 확인하세요.
[INFO] 컨벤션: 기본 (Conventional Commits) [내장 기본값]

============================================================
 [system]
============================================================
작업: 커밋 메시지를 만든다.
- title: 형식 '<type>: <요약>'. type 은 다음 중 하나: feat, fix, docs, refactor, style, test, chore, perf, build, ci.
- title 길이: 50자 이내를 목표로 하고 절대 72자를 넘기지 않는다. 마침표로 끝내지 않는다.
- body: 핵심 변경을 1~4개 불릿으로. 변경된 파일(또는 모듈) 이름을 1~3개 언급한다. 각 불릿은 한 줄.
- summary: 이번 변경을 1~3줄로 요약 (사람이 먼저 읽는 설명).

너는 코드 리뷰 경험이 많은 시니어 개발자다. 주어진 git 변경 사항만 근거로 글을 쓴다.
- 언어: 한국어. 코드 식별자(함수·파일 이름)는 원문 그대로 쓴다.
- 문체: 간결한 서술형. 추측하지 말고 diff 에 있는 사실만 쓴다.
- diff 에 없는 내용(테스트를 실제로 돌렸다는 말, 이슈 번호, 성능 수치 등)은 지어내지 않는다.
- [MASKED:...] 로 가려진 값은 추측하거나 복원하지 않는다.
- 반드시 지정한 JSON 형식으로만 답한다.
============================================================
 [user]
============================================================
## 브랜치
main

## 변경 범위
staged

## 변경된 파일 (git status)
- .env (추가)
- settings.py (추가)

## 변경 통계 (git diff --stat)
 .env        | 1 +
 settings.py | 6 ++++++
 2 files changed, 7 insertions(+)

## diff
```diff
diff --git a/.env b/.env
new file mode 100644
index 0000000..a65adfd
--- /dev/null
+++ b/.env
@@ -0,0 +1 @@
+GEMINI_API_KEY=AIzaSyFAKE11111111111111111111111111111
diff --git a/settings.py b/settings.py
new file mode 100644
index 0000000..5da5d02
--- /dev/null
+++ b/settings.py
@@ -0,0 +1,6 @@
+"""설정 (예제용 가짜 값)."""
+
+GEMINI_KEY = "AIzaSyFAKE00000000000000000000000000000"
+ADMIN_EMAIL = "admin@example.com"
+SUPPORT_PHONE = "010-1234-5678"
+db_password = "fake-password-1234"
```

[INFO] --dry-run: AI API 를 호출하지 않고 종료합니다 (호출 0회).
(종료 코드 0)
````

## 4. 컨벤션 적용 전/후 (보너스: 커밋/PR 템플릿 커스터마이징)

### 적용 전: 기본 규칙 (Conventional Commits)

````text
$ python main.py commit --no-convention
[INFO] Git status 수집 완료: 1개 파일 변경 감지 (staged)
[INFO] Git diff 수집 완료: 17줄
[SAFE] 안전 모드 ON: 마스킹 0건, 민감 파일 제외 0개, diff 17줄 → 17줄 전송
[INFO] 컨벤션: 기본 (Conventional Commits) [내장 기본값]
[INFO] AI API 요청 중... (model=gemini-3.5-flash-lite, temperature=0.3, max_tokens=1024)
[INFO] AI API 호출 1회째 응답 (finishReason=STOP) - 규칙 위반 0건
[DONE] 커밋 메시지 생성 완료 - API 호출 1회, 모델 gemini-3.5-flash-lite, 입력 619 / 출력 110 토큰, 3.0초

============================================================
 변경 요약
============================================================
- wordcount.py 파일의 top_words 함수 로직을 수정했습니다.
- 한 글자 단어를 빈도 계산에서 제외하도록 필터링을 추가했습니다.

--- Commit Message -----------------------------------------
fix: 한 글자 단어를 빈도 계산에서 제외

- wordcount.py에서 한 글자 단어 예외 처리 조건 추가
- top_words 함수의 docstring 업데이트
------------------------------------------------------------

[검증] 제목 24자 (권장 50 / 최대 72) ✓ / 본문 불릿 2개 (1~4) ✓

* AI 초안입니다. 내용이 실제 변경과 맞는지 검토한 뒤 사용하세요.
(종료 코드 0)
````

### 적용 후: 코디세이 저장소 컨벤션 (.ai-gitgen.json)

````text
$ python main.py commit   # 루트의 .ai-gitgen.json 자동 적용
[INFO] Git status 수집 완료: 1개 파일 변경 감지 (staged)
[INFO] Git diff 수집 완료: 17줄
[INFO] 스테이징된 변경만 사용했습니다 (git add 하지 않은 변경은 이번 커밋에 들어가지 않으므로 제외).
[SAFE] 안전 모드 ON: 마스킹 0건, 민감 파일 제외 0개, diff 17줄 → 17줄 전송
[INFO] 컨벤션: 코디세이 미션 저장소 컨벤션 [C:\Users\CEO\AppData\Local\Temp\gitgen_demo_6bkp1b3v\wordcount\.ai-gitgen.json]
[INFO] AI API 요청 중... (model=gemini-3.5-flash-lite, temperature=0.3, max_tokens=1024)
[INFO] AI API 호출 1회째 응답 (finishReason=STOP) - 규칙 위반 0건
[DONE] 커밋 메시지 생성 완료 - API 호출 1회, 모델 gemini-3.5-flash-lite, 입력 780 / 출력 126 토큰, 4.2초

============================================================
 변경 요약
============================================================
- top_words 함수에서 한 글자 단어를 제외하도록 필터링 로직을 추가했습니다.
- docstring을 수정하여 변경된 단어 추출 기준을 명시했습니다.

--- Commit Message -----------------------------------------
Fix: 한 글자 단어 제외 및 docstring 갱신 (top_words)

- wordcount.py: len(word) < 2 조건문 추가
- wordcount.py: top_words 함수 docstring 설명 보강
------------------------------------------------------------

[검증] 제목 42자 (권장 50 / 최대 72) ✓ / 본문 불릿 2개 (1~3) ✓

* AI 초안입니다. 내용이 실제 변경과 맞는지 검토한 뒤 사용하세요.
(종료 코드 0)
````
