---
name: ssh_tmux_channel
description: This skill should be used when the user asks to "use /ssh_tmux_channel", "send command through ssh tmux channel", "upload then run on lx02", "capture tmux pane", or "wait Innovus prompt".
version: 0.1.0
---

# ssh tmux channel

Operate lx02 tmux workflow through an action-based command interface.

## Prerequisites

- Resolve helper path from `LX02_TMUX_HELPER`.
- If `LX02_TMUX_HELPER` is empty, use `D:/AI/ssh_claude_codex/.claude/tools/lx02_tmux.py`.
- Keep execution non-interactive.

## Usage

```bash
/ssh_tmux_channel <action> [args]
```

## Supported Actions

- `upload`
- `run <cmd>`
- `capture [N]`
- `wait [timeout_sec]`
- `upload-run <cmd>`

## Execution

Run mapped helper commands exactly as follows.

### `upload`

```bash
python3 "${LX02_TMUX_HELPER:-D:/AI/ssh_claude_codex/.claude/tools/lx02_tmux.py}" upload
```

### `run <cmd>`

```bash
python3 "${LX02_TMUX_HELPER:-D:/AI/ssh_claude_codex/.claude/tools/lx02_tmux.py}" tmux "<cmd>"
```

### `capture [N]`

```bash
python3 "${LX02_TMUX_HELPER:-D:/AI/ssh_claude_codex/.claude/tools/lx02_tmux.py}" capture [N]
```

### `wait [timeout_sec]`

```bash
python3 "${LX02_TMUX_HELPER:-D:/AI/ssh_claude_codex/.claude/tools/lx02_tmux.py}" wait [timeout_sec]
```

### `upload-run <cmd>`

```bash
python3 "${LX02_TMUX_HELPER:-D:/AI/ssh_claude_codex/.claude/tools/lx02_tmux.py}" upload
python3 "${LX02_TMUX_HELPER:-D:/AI/ssh_claude_codex/.claude/tools/lx02_tmux.py}" tmux "<cmd>"
```

## Output Rules

- Return pane output after each helper command.
- Stop on failure and surface the error text directly.
