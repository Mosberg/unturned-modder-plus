"""Local models (LM Studio, and Cline on LM Studio) for the token-heavy, mechanical parts of a modding session.

  um local doctor                                   server up? which models are loaded?
  um local delegate "<task>" --cwd <folder>        Cline (headless) does a mechanical task; short report back
  um local delegate - --cwd . --plan < task.txt    read-only: answer a question about a folder
  um local digest Logs/Client.log --grep "error|exception|warn"   big file -> short brief
  um local chat "<question>" --file X.dat          one-shot question (no agent loop, cheapest)
  um local vision "QA this" --image shot.png --json
  um local savings                                  tokens processed locally (the offload ledger)

Everything after `um local` is passed to scripts/lmstudio_tool.py (stdlib only); see
`um local <cmd> --help` and skills/lmstudio/SKILL.md ("Offloading from Claude Code") for when to use what.
Local output is a draft: review the diff and run the real checks before trusting it.
"""
from __future__ import annotations

from um._scripts import load_script, register_passthrough, script_path


def tool_path():
    return script_path("lmstudio_tool.py")


def load_tool():
    return load_script("lmstudio_tool.py")


def register(sub):
    register_passthrough(sub, "local", "lmstudio_tool.py", "local LM Studio / Cline: delegate, digest, chat, vision, savings",
                         __doc__)
