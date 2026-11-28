# bin

Launchers for the `um` CLI. Put this folder on PATH and run `um <group> <command>`.

| File | For |
|---|---|
| `um` | bash (Linux, macOS, Git Bash, WSL). Follows symlinks, so it also works linked into `~/.local/bin` |
| `um.cmd` | Windows cmd and PowerShell |

Both run `uv run --project <repo> python -m um`, which creates `.venv` with the dependencies on first use. Set
`UM_NO_UV=1` to use the system Python instead. The Claude Code plugin hook (`hooks/`) puts this folder on PATH
automatically.
