# Unturned Modder: agent instructions

Unturned Modder (`unturned-modder`) is an AI modding platform for **Unturned** (Steam AppID `304930`, Unity
`2022.3.62f3`, Mono) and the SmartlyDressedGames [U3-SDK](https://github.com/SmartlyDressedGames/U3-SDK). The
author and maintainer is **Mosberg**. When someone opens an agent here they almost always want to **mod
Unturned**; the multi-game toolkit it grew from still works for other games.

This file is the single source of instructions. `CLAUDE.md` and `GEMINI.md` import it, and `um providers sync`
copies it into `.github/copilot-instructions.md`, `.clinerules/` and `.cursor/rules/`.

## Start here
1. **Unturned specifics:** the `unturned-u3-sdk` skill (`skills/unturned-u3-sdk/SKILL.md`): routes, `.dat` /
   `.asset` syntax, prefab and layer rules, animals, masterbundles, testing. Its tool is `um u3`
   (`scripts/u3_sdk_tool.py`: `doctor`, `init`, `ids`, `validate`, `bundle`, `install`, `launch`, `log`) and the
   Unity editor bridge is `unity/Editor/UnturnedModderBridge.cs`. This machine's recon is `MODDING_PLAN.md`.
2. **The loop:** `skills/mod-any-game/SKILL.md`: intake → recon → route → lab (backups) → source of truth (the
   U3-SDK and the game's own `.dat` files) → vertical slice → assets → verify in the real game offline →
   showcase → publish.
3. **Search the knowledge base first:** `um kb search "unturned"`, then `"unity"`. Unturned notes are in
   `knowledge/games/unturned/`; everything else is listed in `knowledge/INDEX.md`.
4. **Offload to local models** (below) before spending cloud tokens on mechanical work.
5. **Share what you learned:** write a field note (`um kb new ...`); once Mosberg agrees, open a PR on
   Mosberg/unturned-modder (`um kb pr <note> --yes`). See `knowledge/README.md` and `CONTRIBUTING.md`.

## Multi-agent pipeline
Cloud agents plan, decide and verify. Local models do the volume. Details: `docs/guides/multi-agent.md`.

| Work | Who | Command |
|---|---|---|
| Read a big log or file | LM Studio (local) | `um local digest <file> --grep "error\|exception\|warn"` |
| Bulk mechanical edit from a precise spec | Cline on LM Studio, in a git worktree | `um local delegate "<spec>" --cwd . --worktree` |
| Read-only question about a folder | Cline on LM Studio | `um local delegate - --cwd <dir> --plan < question.txt` |
| `.dat` review after the validator, screenshot QA | LM Studio VLM | `um local chat ... --file X.dat`, `um local vision ... --image shot.png --json` |
| Plan, design, judgment calls, final review | the cloud agent you are | read the short local report and the diff, not the transcript |
| Long mods (days) | `agents/`: `mod-orchestrator` with `mod-game-worker` and `mod-offline-worker` | see `docs/guides/agent-team.md` |

Local output is a draft: review the diff and run the real checks. Run `um local unload --all` before Unity
builds or game sessions on an 8 GB GPU. `um local savings` shows the offload ledger.

## Unturned rules
- **Offline/LAN only.** Launch `Unturned.exe` (no BattlEye) for modded tests. Never start `Unturned_BE.exe`
  with loaders present, never join BattlEye servers with `winhttp.dll`/BepInEx installed, never bypass BattlEye.
- **Respect the U3-SDK license** (source-available, non-commercial). Never commit `Library/`, `Temp/`, game
  DLLs or extracted bundles.
- **Mods with third-party IP stay private** (the Gen 1 Pokémon animal mod, for one). Never upload them to the
  Workshop.
- **Credit:** new files, field notes and releases name Mosberg as the author (`agents:` in field notes names
  the agent and model; the human is Mosberg).

## General rules (full reasoning in `skills/mod-any-game/references/safety.md`)
- **What you can mod:** any game the user owns: single-player, multiplayer, or servers the user hosts. Never
  touch online clients protected by anti-cheat, never write cheats against other players, never bypass
  anti-cheat, DRM or ownership checks.
- **Saves:** `um backup` before modded launches.
- **What you ship:** never commit or publish game files, extracted assets or decompiled code. Keep decompiles
  outside the repo. `um publish check .` enforces it.
- **Processes:** kill by exact PID (`um win kill`), never by name pattern.
- **Ask first** before driving the user's mouse and keyboard (never focus a game with an online mode while
  they're typing), installing loaders into game folders, changing the registry, or publishing anything, PRs
  included.
- **Never send models** game binaries, decompiled code, saves or keys, local or cloud.
- **Keep a journal:** a `MODLOG.md` in the mod's working folder. It becomes your field note at the end.

## Tools
- **`bin/um`** (Windows: `bin\um.cmd`) is the Python CLI; it sets itself up with `uv`. Put `bin/` on PATH or
  `uv tool install git+https://github.com/Mosberg/unturned-modder`. Every group has `--help`; the full list is
  in `docs/cli.md`.
- **MCP:** the fal server (`https://mcp.fal.ai/mcp`, `Authorization: Bearer $FAL_KEY`) is pre-configured for
  each agent from `providers/registry.json`. Without `FAL_KEY` it doesn't connect; `um fal` does the same over
  REST and also finds a key stored with `um fal key set`.
- **Skills** live once in `skills/*/SKILL.md` (Agent Skills format). `.claude/skills` and `.agents/skills` are
  generated copies: edit `skills/`, then run `um providers sync`.
- **Engine playbooks:** `skills/mod-any-game/references/engines/` (`unity.md` covers Unturned's engine).
- **Worked examples** (other games, from upstream): `examples/README.md`.

## Working on the platform itself
- **Layout:** `docs/architecture.md` explains every folder. Provider files are generated: change
  `providers/registry.json` and run `um providers sync`, never hand-edit `.claude-plugin/`, `.codex/`,
  `.cursor/`, `gemini-extension.json`, `opencode.json`, `plugin.json`, `mcp.json` or `.mcp.json`.
- **Python:** 3.10+, deps Pillow, numpy and PyYAML (`uv` handles them via `bin/um`). One module per CLI group
  in `um/`, each with `register(sub)` and a docstring that doubles as `--help`. `scripts/` holds stdlib-only
  tools that also run standalone; `um local` and `um u3` wrap them through `um/_scripts.py`.
- **Windows tools:** `um/ps1/*.ps1` embed C# 5 (Windows PowerShell 5.1's compiler): no string interpolation,
  no `out var`, no expression-bodied members.
- **Checks:** `uv run --with pytest pytest -q tests`, `um providers check`, `um kb check --index`,
  `um publish check .`. CI runs all four.
- **Markdown:** no raw HTML, relative links, forward slashes, no absolute user paths.
- **Wording:** keep skills and docs agent-neutral ("the agent", not a product name) except in sections about
  one specific agent.
