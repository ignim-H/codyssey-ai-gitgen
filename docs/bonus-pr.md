# 보너스: 실제 저장소에 적용한 PR 기록

- 대상: [ignim-H/codyssey-budget-app](https://github.com/ignim-H/codyssey-budget-app) (2-1 미션 저장소)
- 결과: **PR [#1](https://github.com/ignim-H/codyssey-budget-app/pull/1)** `feature/summary-prev-month` → `main` (열어 둠)
- 일시: 2026-12-26 21:12~21:24 KST · 모델 `gemini-3.5-flash-lite` · 컨벤션 `conventions/codyssey.json`
- 아래 블록은 실행 화면 원문이다. 경로의 사용자 폴더만 `~`로 바꿨다.

## 1. 기능 추가 + 커밋 메시지 초안 (첫 시도: 서버 과부하로 실패)

전월 대비 지출 증감 기능을 패치로 넣고 테스트를 돌린 뒤 `ai-gitgen commit`을 불렀다. AI 서버가 `503`을 돌려줘서 초안을 만들지 못했다.

````text

==================== 1/4 브랜치 준비 (feature/summary-prev-month) ====================
Switched to a new branch 'feature/summary-prev-month'

==================== 2/4 기능 패치 적용 + 테스트 ====================
Ran 77 tests in 3.330s

OK

==================== 3/4 실행 기록(docs/demo.md)·README 갱신 ====================
   README: 기능 표 + summary 예시 갱신
250:전월(2026-11) 대비 지출 +161,000원 (+101.9%) - 지난달보다 늘었습니다.
268:전월(2026-10) 대비: 비교할 전월 기록이 없습니다.
287:전월(2026-09) 대비: 비교할 전월 기록이 없습니다.
M  README.md
M  budget_app/formatting.py
M  budget_app/models.py
M  budget_app/services.py
M  docs/demo.md
M  tests/test_cli.py
M  tests/test_services.py

==================== 4/4 ai-gitgen 으로 커밋 메시지 초안 (컨벤션 적용, 실제 API 1~2회) ====================
[INFO] Git status 수집 완료: 7개 파일 변경 감지 (staged)
[INFO] Git diff 수집 완료: 1407줄
[SAFE] 안전 모드 ON: 마스킹 0건, 민감 파일 제외 0개, diff 1407줄 → 201줄 전송
[INFO] 컨벤션: 코디세이 미션 저장소 컨벤션 [~\Documents\codyssey-ai-gitgen\conventions\codyssey.json]
[INFO] AI API 요청 중... (model=gemini-3.5-flash-lite, temperature=0.3, max_tokens=1024)
[ERROR] AI API 오류 HTTP 503 UNAVAILABLE: This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.
[HINT] AI 서버가 바쁩니다(과부하). 잠시 뒤 다시 실행하거나 다른 모델을 쓰세요.

[!] 초안 생성 실패
[!] 이 화면을 캡처해서 Claude 에게 보내 주세요.
````

## 2. 커밋 메시지 초안 (다시 실행: 성공)

````text

==================== ai-gitgen 으로 커밋 메시지 초안 (컨벤션 적용) ====================
   --- 시도 1/3 ---
[INFO] Git status 수집 완료: 7개 파일 변경 감지 (staged)
[INFO] Git diff 수집 완료: 1407줄
[SAFE] 안전 모드 ON: 마스킹 0건, 민감 파일 제외 0개, diff 1407줄 → 201줄 전송
[INFO] 컨벤션: 코디세이 미션 저장소 컨벤션 [~\Documents\codyssey-ai-gitgen\conventions\codyssey.json]
[INFO] AI API 요청 중... (model=gemini-3.5-flash-lite, temperature=0.3, max_tokens=1024)
[INFO] AI API 호출 1회째 응답 (finishReason=STOP) - 규칙 위반 0건
[DONE] 커밋 메시지 생성 완료 - API 호출 1회, 모델 gemini-3.5-flash-lite, 입력 4070 / 출력 229 토큰, 1.6초

============================================================
 변경 요약
============================================================
- 월별 요약에 전월 대비 지출 증감액 및 증감률을 추가하여 지난달과 비교할 수 있도록 개선
- budget_app/models.py 와 budget_app/services.py 에서 이전 달 데이터를 함께 집계하도록 수정
- README.md 및 demo.md 문서에 전월 대비 지출 결과 예시 반영

--- Commit Message -----------------------------------------
Feat: 월별 요약에 전월 대비 지출 증감 표시 추가

- 월별 요약 결과에 전월 대비 지출 증감액과 증감률을 계산하는 기능 구현 (budget_app/models.py, budget_app/services.py)
- 요약 출력 포맷에 전월 비교 문구를 추가하여 출력하도록 수정 (budget_app/formatting.py)
- 문서 및 테스트 코드에 전월 대비 지출 비교 내용 반영 (README.md, docs/demo.md, tests/)
------------------------------------------------------------

[검증] 제목 30자 (권장 50 / 최대 72) ✓ / 본문 불릿 3개 (1~3) ✓
[INFO] ~/Documents/gitgen-kit/bonus/out/commit_draft.txt 에 저장했습니다 → 검토 후 git commit -F ~/Documents/gitgen-kit/bonus/out/commit_draft.txt

* AI 초안입니다. 내용이 실제 변경과 맞는지 검토한 뒤 사용하세요.

완료! (아직 커밋 안 함) Claude 에게 'A 끝' 이라고 알려 주세요.
````

## 3. 커밋 메시지: AI 초안 → 최종본

**AI 초안** (`commit_draft.txt`):

````text
Feat: 월별 요약에 전월 대비 지출 증감 표시 추가

- 월별 요약 결과에 전월 대비 지출 증감액과 증감률을 계산하는 기능 구현 (budget_app/models.py, budget_app/services.py)
- 요약 출력 포맷에 전월 비교 문구를 추가하여 출력하도록 수정 (budget_app/formatting.py)
- 문서 및 테스트 코드에 전월 대비 지출 비교 내용 반영 (README.md, docs/demo.md, tests/)
````

**최종본** (사람이 검토해 고침, 실제 커밋 `0a37670`):

````text
Feat: 월별 요약에 전월 대비 지출 증감 표시 추가

- 파일을 한 번 읽는 같은 흐름에서 앞 달 총지출도 집계해 증감액·증감률 계산 (services.previous_month, MonthlySummary.expense_change/_pct)
- 요약 출력에 "전월(YYYY-MM) 대비 지출 ±N원 (±P%)" 한 줄 추가 - 앞 달 기록이 없으면 비교 안 함, 앞 달 0원이면 비율 생략 (formatting.py)
- 테스트 추가(전월 비교, 1월→전년 12월)와 README·docs/demo.md 실행 예시 갱신
````

| 고친 곳 | 이유 |
| --- | --- |
| 제목 | 그대로 둠 (형식 `Feat:`, 30자) |
| 불릿 1 | 초안은 "models.py, services.py 에서 계산"으로 **파일 이름** 위주였다. 실제 diff 의 핵심인 **파일을 한 번 읽는 같은 흐름에서 앞 달도 집계**한다는 점과 함수·프로퍼티 이름으로 바꿨다 |
| 불릿 2 | 초안에 없던 **경계 처리**(앞 달 기록이 없으면 비교 안 함, 앞 달 0원이면 비율 생략)를 넣었다. 리뷰어가 가장 먼저 물을 부분이다 |
| 불릿 3 | "문서 및 테스트 반영" → 어떤 테스트인지(전월 비교, 1월→전년 12월) 구체적으로 |

## 4. 커밋 · 브랜치 push · PR 초안

````text

==================== 1/3 커밋 (최종 메시지) ====================
commit 0a37670812dc417b7229a212f9da79601459a5be
Author: ignim <192585468+ignim-H@users.noreply.github.com>
Date:   Sat Dec 26 21:20:18 2026 +0900

    Feat: 월별 요약에 전월 대비 지출 증감 표시 추가
    
    - 파일을 한 번 읽는 같은 흐름에서 앞 달 총지출도 집계해 증감액·증감률 계산 (services.previous_month, MonthlySummary.expense_change/_pct)
    - 요약 출력에 "전월(YYYY-MM) 대비 지출 ±N원 (±P%)" 한 줄 추가 - 앞 달 기록이 없으면 비교 안 함, 앞 달 0원이면 비율 생략 (formatting.py)
    - 테스트 추가(전월 비교, 1월→전년 12월)와 README·docs/demo.md 실행 예시 갱신

 README.md                |    3 +-
 budget_app/formatting.py |    8 +
 budget_app/models.py     |   16 +
 budget_app/services.py   |   19 +-
 docs/demo.md             | 1244 +++++++++++++++++++++++-----------------------
 tests/test_cli.py        |    2 +
 tests/test_services.py   |   13 +
 7 files changed, 682 insertions(+), 623 deletions(-)

==================== 2/3 브랜치 push ====================
remote: 
remote: Create a pull request for 'feature/summary-prev-month' on GitHub by visiting:        
remote:      https://github.com/ignim-H/codyssey-budget-app/pull/new/feature/summary-prev-month        
remote: 
To https://github.com/ignim-H/codyssey-budget-app.git
 * [new branch]      feature/summary-prev-month -> feature/summary-prev-month
branch 'feature/summary-prev-month' set up to track 'origin/feature/summary-prev-month'.

==================== 3/3 ai-gitgen 으로 PR 초안 ====================
   --- 시도 1/3 ---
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

* AI 초안입니다. 내용이 실제 변경과 맞는지 검토한 뒤 사용하세요.

완료! Claude 에게 'B 끝' 이라고 알려 주세요. (PR 은 아직 만들지 않음)
````

## 5. PR: AI 초안 → 최종본

**AI 초안** (`pr_draft.md`):

````markdown
Feat: 월별 요약에 전월 대비 지출 증감 계산 및 표시 추가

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
````

**최종본** (실제 PR #1 제목·본문):

````markdown
Feat: 월별 요약에 전월 대비 지출 증감 계산 및 표시 추가

## Why
- 월별 요약을 볼 때 지난달보다 지출이 늘었는지 바로 알고 싶었다 (지금은 두 달을 따로 조회해서 직접 비교해야 함)

## What
- `budget_app/services.py`: `previous_month()` 추가, `LedgerService.summarize`가 파일을 한 번 읽는 같은 흐름에서 앞 달 총지출도 집계
- `budget_app/models.py`: `MonthlySummary`에 `prev_month`·`prev_expense` 필드와 `expense_change`·`expense_change_pct` 프로퍼티 추가
- `budget_app/formatting.py`: 요약 출력에 `전월(YYYY-MM) 대비 지출 ±N원 (±P%)` 한 줄 추가 — 앞 달 기록이 없으면 "비교할 전월 기록이 없습니다", 앞 달 지출 0원이면 비율 생략
- 테스트 2개 추가(전월 비교, 1월→전년 12월), README 기능 표·`summary` 예시와 `docs/demo.md` 실행 기록 갱신 (`docs/demo.md`는 `scripts/demo.py`로 다시 생성해 바뀐 줄이 많음)

## How to Test
- `python -m unittest discover -s tests` → 77개 통과
- `scripts/demo.py` 예시 데이터로 `python -m budget_app summary --month 2026-12 --top 3` → `전월(2026-11) 대비 지출 +161,000원 (+101.9%) - 지난달보다 늘었습니다.` 확인
- 앞 달 기록이 없는 달(예시 데이터의 `--month 2026-10`) → `전월(2026-09) 대비: 비교할 전월 기록이 없습니다.` 확인

## Checklist
- [x] 테스트 통과 (77 OK)
- [x] 기존 출력 형식 유지 (한 줄 추가만)
- [x] README·실행 기록 갱신
- [x] 민감 정보 없음

> 이 PR 의 제목·본문 초안은 [ai-gitgen](https://github.com/ignim-H/codyssey-ai-gitgen) 으로 만들고 사람이 검토해 고쳤다 (빈 Checklist 채움, 테스트 방법 구체화).
````

| 고친 곳 | 이유 |
| --- | --- |
| `## Checklist` | 초안에서 **비어 있었는데 검증이 통과시켰다** → 직접 채우고, 도구의 검증 빈틈으로 고쳤다 (README 12장) |
| `## How to Test` | `--month YYYY-MM` 같은 틀만 있었다 → 실제 명령과 기대 출력 3개로 |
| `## What` | 파일별 변경에 함수·필드 이름과 경계 처리를 붙였다. `docs/demo.md` 변경 줄이 많은 이유(스크립트로 다시 생성)도 적었다 |
| 끝 줄 | AI 초안을 사람이 검토해 고쳤다는 사실을 밝혔다 |

## 6. PR 생성

PR 생성은 공개 작업이라 사용자 확인을 받은 뒤 실행했다.

````text

==================== PR 생성: feature/summary-prev-month → main ====================
   PR #1 Feat: 월별 요약에 전월 대비 지출 증감 계산 및 표시 추가
   https://github.com/ignim-H/codyssey-budget-app/pull/1

완료! Claude 에게 'C 끝' 이라고 알려 주세요.
````

## 7. 적용하면서 찾은 문제와 고친 내용

| 문제 | 증거 | 고친 내용 | 확인 |
| --- | --- | --- | --- |
| AI 서버 과부하(503) 한 번에 바로 실패 | 1장 `[ERROR] AI API 오류 HTTP 503 UNAVAILABLE` | `gitgen/llm.py`: 429/503 이면 5초·15초 뒤 **최대 2번** 같은 요청을 다시 보냄. 다른 오류(404 등)는 다시 보내지 않음 | 테스트 3개: 503→성공, 503×3→2번만 재시도 후 종료 5, 404→재시도 없음 |
| 빈 `## Checklist`가 "규칙 위반 0건" | 4장 `## Checklist` 아래 빈 줄, `[검증] ... ✓` | `gitgen/validate.py`: 컨벤션의 추가 섹션도 1개 이상 불릿 필수 → 비면 재생성 → 그래도 비면 "(검토 필요)" | 테스트 2개: 규칙 검사, 빈 섹션 → 재생성 |
