# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository purpose

This repository is a lightweight Claude Code harness for operating a remote Innovus session on `lx02` via `tmux`.

## Common commands

- Start Claude with this repo’s defaults:
  - `./start_codex.bat [claude-args]`
  - This script sets gateway/auth env vars and runs `claude --dangerously-skip-permissions --model gpt-5.3-codex`.

- Install Python dependency required by the helper:
  - `python -m pip install paramiko`

- Send one command into remote tmux:
  - `python .claude/tools/lx02_tmux.py tmux "<command>"`

- Capture recent tmux output:
  - `python .claude/tools/lx02_tmux.py capture 30`

- Wait until Innovus prompt returns:
  - `python .claude/tools/lx02_tmux.py wait 300`

- Upload default Tcl payloads to remote work dir:
  - `python .claude/tools/lx02_tmux.py upload`

- Upload one local file to remote work dir:
  - `python .claude/tools/lx02_tmux.py upload-file "D:/path/file.tcl" "remote_name.tcl"`

### Build / lint / test

- There is no app build pipeline, linter config, or automated test suite in this repository.
- Single-check workflow is an action-level smoke test, for example:
  - `python .claude/tools/lx02_tmux.py capture 20`

## High-level architecture

- `start_codex.bat`
  - Entry point for launching Claude with project-specific env vars and model defaults.

- `.claude/settings.local.json`
  - Defines runtime env for remote control (`LX02_TMUX_HELPER`, `TMUX_HELPER`, `TMUX_HOST`, `TMUX_USER`, `TMUX_TARGET`).

- `.claude/commands/*.md`
  - Slash-command wrappers (`/lx02`, `/ssh_tmux_channel`, `/tmux-send`, `/tmux-capture`) that map user actions to helper invocations.

- `.claude/tools/lx02_tmux.py`
  - Core integration layer (Paramiko SSH + tmux command execution).
  - Main action handlers:
    - `tmux`: send keys/command to target pane
    - `capture`: capture pane text
    - `wait`: poll for `innovus ... >` prompt
    - `upload` / `upload-file`: transfer Tcl files to remote work directory

## Important operational notes

- Command wrappers include fallback helper paths under `D:/AI/ssh_claude_codex/...`, while local settings currently point helper vars to `D:/AI/codex_wrk/...`.
- Prefer environment-based helper resolution (`LX02_TMUX_HELPER` / `TMUX_HELPER`) so command wrappers and runtime stay aligned.
- Remote defaults (host/user/target/work dir) are embedded in `lx02_tmux.py` and can be overridden by environment variables.