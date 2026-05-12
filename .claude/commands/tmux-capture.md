---
name: tmux-capture
description: This skill should be used when the user asks to "capture remote tmux output", "show tmux pane logs", "使用 /tmux-capture", or "看 Innovus 畫面輸出".
version: 0.1.0
---

# tmux capture

Capture recent output from the configured remote tmux target.

## Prerequisites

- Resolve helper path from `TMUX_HELPER`.
- If `TMUX_HELPER` is empty, resolve from `LX02_TMUX_HELPER`.
- If both are empty, use `D:/AI/ssh_claude_codex/.claude/tools/lx02_tmux.py`.

## Usage

```bash
/tmux-capture [lines]
```

## Execution

- If no argument is provided, capture default line count.
- If `lines` is provided, pass it directly.

### Default

```bash
python3 "${TMUX_HELPER:-${LX02_TMUX_HELPER:-D:/AI/ssh_claude_codex/.claude/tools/lx02_tmux.py}}" capture
```

### With line count

```bash
python3 "${TMUX_HELPER:-${LX02_TMUX_HELPER:-D:/AI/ssh_claude_codex/.claude/tools/lx02_tmux.py}}" capture "$ARGUMENTS"
```

## Error Handling

- If helper execution fails, return stderr/stdout and stop.
