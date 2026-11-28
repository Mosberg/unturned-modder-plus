# hooks

Claude Code plugin hooks.

| File | What |
|---|---|
| `hooks.json` | Plugin hook config: runs `add-to-path.sh` on SessionStart (startup, resume, clear, compact) |
| `add-to-path.sh` | Appends the toolkit's `bin/` to PATH through `$CLAUDE_ENV_FILE`, converting `C:/...` roots to POSIX so PATH isn't split at the drive colon |

In a clone, `.claude/settings.json` registers the same hook with `$CLAUDE_PROJECT_DIR`.
