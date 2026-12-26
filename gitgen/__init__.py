"""ai-gitgen: git status / git diff 를 읽어 AI 로 커밋 메시지와 PR 초안을 만드는 CLI.

흐름: Git 수집(gitinfo) → 안전 처리(safety) → 프롬프트(prompts) → AI 호출(llm) → 검증·다듬기(validate) → 출력(render)
"""

__version__ = "1.0.0"
