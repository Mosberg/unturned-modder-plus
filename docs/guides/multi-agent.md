# Multi-agent pipeline

Cloud agents (Claude Code, Codex, Copilot, Gemini, Antigravity, ...) are good at judgment and expensive per
token. Local models in LM Studio are free per token and good at volume. The pipeline gives each the work it
is best at, and every hand-off produces something small that the next agent can verify.

```mermaid
flowchart TD
  U[User request] --> L["Lead agent (cloud): plan, decide, verify"]
  L -->|big log or file| D["um local digest: LM Studio summary"]
  L -->|bulk mechanical edit from a precise spec| W["um local delegate --worktree: Cline on LM Studio"]
  L -->|.dat review, screenshot QA| V["um local chat / vision: LM Studio VLM"]
  L -->|multi-day mod| O["agents/mod-orchestrator"]
  O --> G[mod-game-worker: the only one that touches the game]
  O --> F[mod-offline-worker: studies, designs, generators]
  D & W & V --> R[short report + diff]
  R --> L
  L --> C["Real checks: tests, um providers check, um kb check, um publish check, in-game"]
```

## Roles

| Role | Typical agent | Owns | Never |
|---|---|---|---|
| **Lead** | Claude Code, Codex, Copilot Chat, Gemini, Antigravity | the plan, design decisions, reviewing diffs, the real checks, talking to the user | reads a 50 MB log itself, or retypes 300 files by hand |
| **Local worker** | Cline on LM Studio (`um local delegate`) | mechanical edits from an exact spec, in a git worktree | merges its own work |
| **Local reader** | LM Studio (`um local digest`, `chat`, `vision`) | summaries, first-pass reviews, screenshot QA | has the last word: its output is advisory |
| **Game worker** | `agents/mod-game-worker` | building, deploying, launching and measuring in the real game | runs in parallel with another game worker |
| **Offline worker** | `agents/mod-offline-worker` | references, designs, generators tested against stubs | launches the game |

## Hand-off rules

1. **Specs, not wishes.** A delegated task names the files, the exact change and how to check it. "Rename X
   to Y in `um/*.py` and run `pytest -q tests/test_um.py`" works; "clean up the code" doesn't.
2. **Worktrees for writes.** `um local delegate ... --worktree` keeps local edits off your branch until you
   have read the diff.
3. **Short reports.** Read the summary and the diff, not the transcript. That is where the token savings
   come from.
4. **Real checks decide.** Tests, `um providers check`, `um kb check --index`, `um publish check .` and the game
   itself, never a model's say-so.
5. **One GPU, one job.** On an 8 GB GPU run `um local unload --all` before Unity builds or game sessions.
6. **Nothing private leaves.** No game binaries, decompiled code, saves or keys go to any model, local or cloud.

## Commands

```bash
um local doctor                                          # server up, models loaded?
um local digest "<Unturned>/Logs/Client.log" --grep "error|exception|warn"
um local delegate "<precise spec>" --cwd . --worktree    # Cline on LM Studio, in a worktree
um local delegate - --cwd skills --plan < question.txt   # read-only question about a folder
um local chat "Which keys does an Animal .dat need?" --file MyMod/Animals/Wolf/Wolf.dat
um local vision "Is the new animal visible and textured?" --image shot.png --json
um local savings                                         # the offload ledger
```

The VS Code extension has the same commands in the palette (**Unturned Modder: Digest a File with the Local
Model**, **Delegate a Task to Cline on LM Studio**, **Show Local Offload Savings**).

## Using several cloud agents

The repo is set up so any of them can take the lead role with the same instructions, skills and MCP
servers (see [providers.md](../providers.md)). Practical patterns:

- **Second opinion.** One agent writes, another reviews the diff with only the diff and `AGENTS.md` as context.
- **Split by surface.** One agent on the Unity/C# side (`unity/`), another on `.dat` content and Python tools.
- **Budget routing.** When one provider's quota runs low, the next one picks up from the `MODLOG.md` journal,
  which every agent keeps current.

Never let two agents write the same working tree at once: give each its own branch or worktree.
