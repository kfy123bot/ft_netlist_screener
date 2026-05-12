---
name: tmux-send
description: This skill should be used when the user asks to "send command to remote tmux", "run one command in lx02 tmux", "使用 /tmux-send", or "push command into Innovus pane".
version: 0.1.0
---

# tmux send

Send one command to the configured remote tmux target.

## Prerequisites

- Resolve helper path from `TMUX_HELPER`.
- If `TMUX_HELPER` is empty, resolve from `LX02_TMUX_HELPER`.
- If both are empty, use `D:/AI/ssh_claude_codex/.claude/tools/lx02_tmux.py`.

## Usage

```bash
/tmux-send <command>
```

## Execution

1. Validate that `<command>` is not empty.
2. Execute helper `tmux` action.
3. Return the captured pane output printed by helper.

```bash
python3 "${TMUX_HELPER:-${LX02_TMUX_HELPER:-D:/AI/ssh_claude_codex/.claude/tools/lx02_tmux.py}}" tmux "$ARGUMENTS"
```

## Error Handling

- If `$ARGUMENTS` is empty, return usage.
- If helper execution fails, return stderr/stdout and stop.
