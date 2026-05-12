@echo off
set ANTHROPIC_BASE_URL=http://aigateway.fitipower.inc
set ANTHROPIC_AUTH_TOKEN=sk-personal-SeneU6zVfPTNjTAAZ-kevin.yao

set CLAUDE_CODE_AUTO_APPROVE=true

::claude %*  --dangerously-skip-permissions
::claude %*  --dangerously-skip-permissions --model gemini-3.1-pro-preview
claude %*  --dangerously-skip-permissions --model gpt-5.3-codex
