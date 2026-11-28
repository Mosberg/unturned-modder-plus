# Unturned Modder

![Unturned Modder](docs/media/banner.png)

**An extensible AI modding platform for Unturned.** Skills, tools, a knowledge base and provider integrations
that take an idea (a new gun, a vehicle, a herd of custom animals) to a masterbundle you have tested in the real
game, offline. Any AI agent can drive it: Claude Code, Codex, Gemini, Copilot, Cline, Cursor, OpenCode,
Antigravity, and local models in LM Studio.

- **Game:** *Unturned* (Steam AppID `304930`, Unity `2022.3.62f3`, Mono)
- **SDK:** [SmartlyDressedGames/U3-SDK](https://github.com/SmartlyDressedGames/U3-SDK)
- **Repository:** [Mosberg/unturned-modder](https://github.com/Mosberg/unturned-modder)
- **Author and maintainer:** [Mosberg](https://github.com/Mosberg); based on
  [rehan-remade/universal-modder](https://github.com/rehan-remade/universal-modder) (MIT), see [Credits](#credits)

## What it does

The agent checks your Steam install and the U3-SDK project, scaffolds `.dat` / `.asset` files with free IDs and
GUIDs, sets up prefabs through a Unity editor bridge, builds and checks the masterbundle, installs it into
`Sandbox/`, launches Unturned offline, reads the log, and QAs screenshots with a local vision model. Then it
writes down what it learned for the next session. Mechanical, token-heavy steps run on local models, so cloud
usage goes to decisions.

## Platform at a glance

| Capability | What you get | Where |
|---|---|---|
| **Unturned content** | U3-SDK doctor, scaffolding, ID/GUID allocation, `.dat` lint, masterbundle checks, Sandbox install, offline launch, log reading | `um u3`, [`skills/unturned-u3-sdk`](skills/unturned-u3-sdk/SKILL.md), [`unity/`](unity/) |
| **Agent framework** | One instruction file, 15 skills, a three-agent team for long mods, a multi-agent pipeline | [`AGENTS.md`](AGENTS.md), [`skills/`](skills/), [`agents/`](agents/), [multi-agent guide](docs/guides/multi-agent.md) |
| **Local AI** | LM Studio chat and vision, log digests, Cline delegation in git worktrees, a savings ledger | `um local`, [`skills/lmstudio`](skills/lmstudio/SKILL.md) |
| **Provider integrations** | Plugin manifests, MCP configs, rules and skill mirrors for every agent, generated from one registry | `um providers`, [`providers/`](providers/) |
| **Assets** | fal and ComfyUI generation; cutout, fit, pixelate, sheets, seamless textures; GLB to sprite frames in Blender | `um fal`, `um comfy`, `um sprite`, `um render3d` |
| **Game automation** | Launch, screenshot, input and recording of the game window on Windows | `um win`, [`skills/game-automation`](skills/game-automation/SKILL.md) |
| **Quality gates** | Pre-release lint (no game files, decompiled code or keys), save backups, generated-file checks | `um publish`, `um backup`, `um providers check` |
| **Knowledge** | 390+ field notes on how games were modded, engine playbooks, Unturned references | `um kb`, [`knowledge/`](knowledge/) |
| **Front ends** | VS Code command palette, OpenCode tool, Claude Code hooks | [`extension/`](extension/), [`plugins/`](plugins/), [`hooks/`](hooks/) |

## Supported AI providers

Grouped by capability. Every entry is generated from [`providers/registry.json`](providers/registry.json); the
full table with skills, MCP files and install steps is [`docs/providers.md`](docs/providers.md).

| Capability | Provider | Status | Reads |
|---|---|---|---|
| **Coding agents** | [Claude Code](https://marketplace.visualstudio.com/items?itemName=anthropic.claude-code) | Supported | `CLAUDE.md`, `.claude/skills/`, `.mcp.json`, `.claude-plugin/` |
| | [OpenAI Codex](https://marketplace.visualstudio.com/items?itemName=openai.chatgpt) | Supported | `AGENTS.md`, `.agents/skills/`, `.codex/config.toml`, `.codex-plugin/` |
| | [Gemini CLI / Code Assist](https://marketplace.visualstudio.com/items?itemName=Google.geminicodeassist) | Supported | `GEMINI.md`, `gemini-extension.json` |
| | [Cline](https://marketplace.visualstudio.com/items?itemName=saoudrizwan.claude-dev) | Supported | `.clinerules/` (also the local worker for `um local delegate`) |
| | [Cursor](https://cursor.com) | Supported | `.cursor/rules/`, `.cursor/mcp.json`, `.cursor-plugin/` |
| | [OpenCode](https://opencode.ai) | Supported | `AGENTS.md`, `opencode.json`, `plugins/opencode/` |
| | [Google Antigravity](https://marketplace.visualstudio.com/items?itemName=Google.google-antigravity) | Instructions only | `AGENTS.md`, `GEMINI.md` |
| **IDE assistants** | [GitHub Copilot Chat](https://marketplace.visualstudio.com/items?itemName=GitHub.copilot-chat) | Supported | `.github/copilot-instructions.md`, `.vscode/mcp.json` |
| | [Sixth AI](https://marketplace.visualstudio.com/items?itemName=Sixth.sixth-ai) | Instructions only | `AGENTS.md` |
| **Local models** | [LM Studio](https://lmstudio.ai) | Supported | `um local`, `skills/lmstudio/` |
| | [ComfyUI](https://www.comfy.org) | Supported | `um comfy` |
| **Inference services** | [fal](https://fal.ai) | Supported | `um fal`, the fal MCP server in every config |
| | [NVIDIA NIM](https://build.nvidia.com) | Planned | |
| **Open formats** | [Agent Plugins](https://agent-plugins.org) | Supported | `plugin.json`, `mcp.json`, `AGENTS.md` |

## Architecture

One source of truth per concern; everything tool-specific is generated and checked in CI. Details and the
reasoning: [`docs/architecture.md`](docs/architecture.md).

```text
unturned-modder/
├── AGENTS.md            instructions for every agent (CLAUDE.md and GEMINI.md import it)
├── providers/           registry.json: plugin metadata, MCP servers, every provider by capability
├── skills/              every skill, once (Agent Skills format)
├── agents/              the long-mod team: orchestrator, game worker, offline worker
├── um/                  the Python CLI, one module per command group
├── scripts/             stdlib tools that also run standalone (u3_sdk_tool.py, lmstudio_tool.py)
├── bin/                 um launchers (bash and Windows)
├── unity/               the U3-SDK editor bridge
├── extension/           the VS Code extension
├── plugins/             provider plugins that need code (OpenCode)
├── hooks/               Claude Code plugin hooks
├── knowledge/           field notes: games/, techniques/, INDEX.md
├── examples/            complete worked mods for other games
├── docs/                architecture, providers, CLI reference, guides, media
├── tests/               pytest suite, including the generated-files check
└── generated            .claude/ .claude-plugin/ .agents/ .codex/ .codex-plugin/ .cursor/
                         .cursor-plugin/ .clinerules/ .github/copilot-instructions.md .vscode/mcp.json
                         .mcp.json mcp.json plugin.json gemini-extension.json opencode.json
```

Most folders have a README that explains their purpose; `bin/` and `agents/` are described in `docs/architecture.md` (files there become commands and agents).

## Install

| Agent | Install |
|---|---|
| **Claude Code** | `/plugin marketplace add Mosberg/unturned-modder`, then `/plugin install unturned-modder@unturned-modder` |
| **Codex** | `codex plugin marketplace add Mosberg/unturned-modder`, then `codex plugin add unturned-modder@unturned-modder` |
| **Gemini CLI** | `gemini extensions install https://github.com/Mosberg/unturned-modder` |
| **VS Code / Copilot** | Enable `chat.plugins.enabled`, run **Chat: Install Plugin From Source**, enter the repo URL |
| **Cursor, Cline, OpenCode, Antigravity, others** | `git clone https://github.com/Mosberg/unturned-modder` and start the agent inside it |

The repository is private, so each needs a GitHub login that can read it. In a clone every agent finds its
instructions, skills and MCP servers where it looks for them.

**The `um` CLI anywhere:** `uv tool install git+https://github.com/Mosberg/unturned-modder`.

**The VS Code extension:** `cd extension && npm ci && npm run compile`, then F5 (see [`extension/`](extension/)).

**Requirements:** Git, Python 3.10+ and `uv`. For Unturned: Steam with Unturned, Unity Hub with Unity
`2022.3.62f3` and a U3-SDK clone. Optional: LM Studio (local models, no key), Blender (3D), ffmpeg (video), a
[fal](https://fal.ai/dashboard/keys) key (`um fal key set`). Everything is in [`REQUIREMENTS.md`](REQUIREMENTS.md).

## Quick start

```bash
export PATH="$PWD/bin:$PATH"            # Windows: add bin\ to PATH; bin\um.cmd runs the same CLI

um u3 doctor --sdk-dir ../U3-SDK         # Steam, Unturned, Unity, U3-SDK, Blender, loaders
um local doctor                          # LM Studio server and models
um backup create --name unturned "$USERPROFILE/AppData/LocalLow/Smartly Dressed Games/Unturned"

um u3 init --out MyMod --bundle-name my_mod --with-animal
um u3 ids --type Animal --count 5 --scan MyMod
#    ... build prefabs in Unity (Window > Unturned > Unturned Modder), export the masterbundle ...
um u3 validate --dir MyMod --vanilla
um u3 install --dir MyMod                # -> Unturned/Sandbox/MyMod
um u3 launch --mode offline --windowed 1280x720 --exec
um u3 log --mod MyMod
um local vision "QA: is the new animal visible and textured?" --image shot.png --json
```

Every command is listed in [`docs/cli.md`](docs/cli.md); every group has `--help` with examples.

### Try asking your agent

> Make a new Unturned carbine with the U3-SDK: a v2 blueprint, a custom icon, and a masterbundle I can test
> offline.

> Add a custom animal to Unturned from this Bedrock model, with working ragdoll and idle/run/attack clips.

> Review my `.dat` files with the local model in LM Studio, then screenshot-QA the item in game.

The agent starts with the **unturned-u3-sdk** skill for Unturned specifics and **mod-any-game** for the loop:
search the knowledge base, recon, pick a route, set up a lab with backups, read the source of truth, build one
working slice, make the assets, verify in the real game offline, record it, package it, write a field note.

## Rules it follows

- **Offline and single-player only.** `Unturned.exe` launched directly runs without BattlEye; that is for
  offline or LAN play. The tools never start `Unturned_BE.exe`, never inject into BattlEye servers, and never
  help bypass anti-cheat, DRM or ownership checks.
- **No game files ship.** No `Assembly-CSharp.dll`, extracted bundles, decompiled code, or U3-SDK `Library/` and
  `Temp/` folders. Respect the U3-SDK's license.
- **Back up before every modded launch** (`um backup`), and kill processes by PID only.
- **Ask first** before driving your mouse and keyboard, changing Steam or game folders, or publishing anything.
- **Never send models** game binaries, decompiled code, saves or keys.

Full reasoning: [`skills/mod-any-game/references/safety.md`](skills/mod-any-game/references/safety.md).

## Privacy

No telemetry and no server of its own: data goes only to the service a command calls (fal, Sprixen,
Voidless, GitHub) or stays on your machine (LM Studio, ComfyUI). Details: [`docs/privacy.md`](docs/privacy.md).

## Knowledge base

```bash
um kb search "unturned"
um kb new --game "Unturned" --title "A custom carbine" --from-scan unturned --agent "<agent> (<model>)"
um kb check knowledge/games/unturned/a-custom-carbine.md
um kb pr knowledge/games/unturned/a-custom-carbine.md --yes     # opens a PR on Mosberg/unturned-modder
```

Unturned notes are in [`knowledge/games/unturned/`](knowledge/games/unturned/), and the U3-SDK references are in
[`skills/unturned-u3-sdk/references/`](skills/unturned-u3-sdk/references/). The other notes, listed in
[`knowledge/INDEX.md`](knowledge/INDEX.md), cover other games and engines; the Unity and BepInEx ones carry over
directly. Contribution rules: [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Development

```bash
uv run --with pytest pytest -q tests     # tests
um providers check                       # generated provider files are current
um kb check --index                      # knowledge base valid, index current
um publish check .                       # nothing that shouldn't ship
```

After editing `skills/`, `AGENTS.md` or `providers/registry.json`, run `um providers sync`. CI runs all of the
above plus the VS Code extension build. VS Code users get them as tasks (`.vscode/tasks.json`).

## Roadmap

- NVIDIA NIM as a second local/cloud inference backend for `um local`.
- Dedicated config for Antigravity and Sixth once their formats are stable.
- Blockbench, LibreSprite, Paint.NET and GIMP hand-offs in the asset pipeline (today: `um sprite`, Blender).
- Workshop packaging for content mods without third-party IP.

## Credits

- **Unturned Modder** is written and maintained by **Mosberg**: the Unturned U3-SDK toolchain, the LM Studio
  LLM/VLM bridge, the Unity editor bridge, the provider registry, the VS Code extension, the Unturned field notes
  and the documentation.
- It is based on **universal-modder** by Rehan and its contributors
  ([rehan-remade/universal-modder](https://github.com/rehan-remade/universal-modder)). The `um` CLI, the general
  skills, the agent team and the multi-game knowledge base come from there, under the MIT license. Field notes
  about other games keep their original authors in their front matter.
- *Unturned* and the U3-SDK are by [Smartly Dressed Games](https://smartlydressedgames.com/). This project isn't
  affiliated with or endorsed by them.
- Built on Unity, BepInEx, Harmony, ILSpy, UnityPy, LM Studio, Cline, Blender and [fal](https://fal.ai).

MIT licensed. See [`LICENSE`](LICENSE).
