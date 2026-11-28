---
name: lmstudio
description: Use a local LM Studio server (LLM and VLM, OpenAI-compatible API on localhost:1234), and Cline running on it, from the modding workflow, with no cloud keys. Use to save Claude Code usage and tokens by offloading mechanical work (um local delegate for bulk edits and boilerplate via headless Cline, um local digest for big logs and build output, um local savings for the ledger), to get a second-opinion review of Unturned .dat/.asset files after the validator, to QA game screenshots, renders or item icons with a vision model (structured JSON), to stream answers token by token, to keep a multi-turn conversation in a history file, or when the user asks for local/offline models or LM Studio.
license: MIT
metadata:
  author: Mosberg
---

# LM Studio: local LLM + VLM

`scripts/lmstudio_tool.py` is a stdlib-only client (Python 3.10+, no pip installs). It talks to LM Studio's
OpenAI-compatible `/v1/chat/completions` endpoint and its native `/api/v0/models` endpoint. The native
endpoint reports each model's `type` (`llm` / `vlm` / `embeddings`), `state` (`loaded` / `not-loaded`) and
`capabilities`.

## Setup
1. Start the server: `lms server start` (or LM Studio > Developer > Start server). It listens on
   `http://localhost:1234`.
2. Check it: `python scripts/lmstudio_tool.py doctor`. It lists the models and whether a chat model and a
   vision model exist.
3. Optionally preload a model: `python scripts/lmstudio_tool.py load <id> --context 8192`. A model that's named
   but not loaded is JIT-loaded on first use (slower first call).
4. Optional environment variables:
   - `LM_STUDIO_BASE_URL`: e.g. `http://192.168.1.5:1234`; `/v1` is stripped.
   - `LM_API_TOKEN`: only if server auth is on.
   - `LM_STUDIO_MODEL` / `LM_STUDIO_VLM_MODEL`: default models.
   - `LM_STUDIO_TIMEOUT`: seconds, default 300.

## Commands
```bash
python scripts/lmstudio_tool.py models --type vlm
python scripts/lmstudio_tool.py chat "Which keys does an Unturned Animal .dat need?" --stream
python scripts/lmstudio_tool.py chat - --file MyMod/Items/Guns/X/X.dat < question.txt    # stdin + attached file
python scripts/lmstudio_tool.py chat "And for a Gun?" --history .lm_history.json         # multi-turn
python scripts/lmstudio_tool.py vision "QA this screenshot; the subject is a custom wolf" --image shot.png --json
python scripts/lmstudio_tool.py vision "Compare these icons" --image "icons/*.png"
python scripts/lmstudio_tool.py review --dir MyMod --only-flagged --stream
python scripts/lmstudio_tool.py bench qwen/qwen3.5-9b qwen3.5-4b --context 16384       # tok/s on this PC
python scripts/lmstudio_tool.py tune qwen/qwen3.5-9b --profile coding                 # write tuned defaults
python scripts/lmstudio_tool.py presets --family qwen35                               # Preset dropdown entries
```
- **Picking a model.** `--image` switches to a VLM automatically. Loaded models win; otherwise the tool follows the
  measured preference order (9B, then 35B-A3B, then 4B). `--model` or `LM_STUDIO_MODEL` /
  `LM_STUDIO_VLM_MODEL` overrides it.
- **`--json` on `vision`** uses a fixed QA schema: `subject_visible`, `summary`, and `issues[]` with kinds like
  `invisible`, `black_or_untextured`, `washed_out`, `wrong_scale`, `wrong_orientation`, `floating_or_sunk`.
  `--json-schema FILE` takes your own schema.
- **Reasoning models (Qwen 3.5 and the like)** think before answering. `<think>` / `reasoning_content` is
  hidden unless you pass `--show-thinking`. Don't set `--max-tokens` too low: the tool says so when the model
  ran out while still thinking.
- **`review`** runs `u3_sdk_tool.py`'s validator first and gives the model its findings, so the model only adds
  what a parser can't know.

## Models and settings that were measured, not guessed
Run `python scripts/lmstudio_tool.py bench <model...>` on any new machine. It loads each model, times a fixed
coding prompt through `/api/v0` stats, and unloads it.

**Reference machine:** RTX 3070 8 GB, Ryzen 5 3600, 32 GB DDR4. Every model ran with flash attention, a Q8_0
K/V cache, full GPU offload and 6 threads (the physical cores).

| Role | Model | Context | tok/s | Notes |
|---|---|---|---|---|
| Best quality (coding, agents) | `qwen/qwen3.6-35b-a3b` (MoE, Q4_K_M, vision) | 32K | 20.8 | All experts in RAM. Needs ~22 GB free RAM, so close Unity/the game. |
| Daily driver + vision (default), Cline | `qwen/qwen3.5-9b` (Q4_K_M, vision) | 32K | 57.0 | Fully on GPU (7.5 GB). It was 24.5 tok/s on auto settings. 48K spills VRAM (25.8 tok/s). |
| Fast / quick vision | `qwen3.5-4b` (Q6_K, vision, thinking off) | 32K | 67.5 | Less reliable at screenshot QA (it missed a Charizard the 9B and the 35B saw). |
| Alternative vision | `google/gemma-4-e4b` | 16K | 70.8 | It was 38.7 tok/s on auto settings. |
| Tiny tool-calling | `ibm/granite-4-micro` | 32K | 98.9 | No vision. |

**What we learned while measuring:**
- **MoE offload.** `numCpuExpertLayersRatio` = `max` (all experts on the CPU) was fastest. Ratios 0.8/0.6
  overflowed the 8 GB and dropped to 5–6 tok/s. The experimental MoE expert cache didn't help.
- **Dense 27B (Qwen3.8-27B).** At Q4 it is ~16 GB, so on 8 GB of VRAM it runs mostly from RAM and is far slower
  than the 35B-A3B MoE. It isn't recommended on this class of GPU.
- **KV cache types.** llama.cpp has `f16`, `q8_0`, `q5_1`, `q5_0`, `q4_1`, `q4_0` and `iq4_nl`; there is no
  "Q6_K" KV cache. `q8_0` halves the KV memory at a negligible quality cost.
- **Reasoning loops.** Qwen 3.5 4B/9B with thinking on will think until the context is full on questions they
  can't answer. Guards: `tune` sets the reasoning budget (4096 / 8192), thinking requests are capped at 12000
  tokens, and streaming shows `[thinking... N tokens]`.

**Applying it:**
```bash
python scripts/lmstudio_tool.py tune qwen/qwen3.5-9b --profile coding --context 32768   # Load + Inference defaults
python scripts/lmstudio_tool.py tune qwen3.5-4b --profile vision --context 32768
python scripts/lmstudio_tool.py tune qwen/qwen3.6-35b-a3b --profile coding --context 32768 --moe-cpu max
python scripts/lmstudio_tool.py presets --family qwen35    # "UM Coding/General/Vision/Fast/Creative" presets
```
- **What `tune` writes.** It writes LM Studio's per-model defaults
  (`~/.lmstudio/.internal/user-concrete-model-default-config/<path>.json`, backed up to `.bak`), which are what
  the Load and Inference tabs show. Fields it doesn't own are kept, e.g. the vision projector's
  `--image-min-tokens`. API calls use these defaults too. Reload the model afterwards.
- **Sampling follows the model vendors, not one-size-fits-all values.**
  - Qwen 3.5/3.6 coding with thinking: temperature 0.6, top-p 0.95, top-k 20, min-p off, presence 0.
  - Qwen general with thinking: 1.0 / 0.95 / 20, presence 1.5.
  - Qwen without thinking (vision, fast): 0.7 / 0.8 / 20, presence 1.5.
  - Gemma: 1.0 / 0.95 / 64.
  - Repeat penalty is **off** everywhere. llama.cpp's default of 1.1 penalises the brackets and indentation that
    code repeats on purpose.
  - Don't use temperature 0–0.2 with Qwen thinking: Qwen warns it causes endless repetition.
- **Per request.** The tool sends the same profile (`--profile coding|general|vision|fast|creative`) and toggles
  thinking with `reasoning_effort` (`--think` / `--no-think`). LM Studio ignores `chat_template_kwargs`.

## Offloading from Claude Code (save usage and tokens)
Claude Code is the lead: it decides, reads the source of truth, drives the game and verifies. The local model
is a free worker for jobs whose **input or output is large but whose judgment is small**. Hand those off and
read back only the short result.

```bash
um local delegate "<task>" --cwd <folder> [--worktree] [--file spec.md]  # Cline (headless) edits files
um local delegate - --cwd <folder> --plan < question.txt                  # read-only answer about a folder
um local digest Logs/Client.log --grep "error|exception|warn" --focus "<what you are debugging>"
um local chat "<question>" --file X.dat --no-think                        # one-shot, no agent loop
um local vision "QA: is the custom wolf visible and textured?" --image shot.png --json
um local savings --since 2026-11-28                                       # what stayed local
```
(Without `um`: `python scripts/lmstudio_tool.py <same args>`.)

**What to send where:**

| Send to the local model | Keep in Claude Code |
|---|---|
| Digesting big logs: `Client.log`, Unity `-logFile` build logs, BepInEx/`Player.log`, test output (`digest`) | Deciding what a log means for the design, and the fix |
| Bulk mechanical edits from a precise spec: many `.dat`/`English.dat` files, localization, renames, config tables, README/option tables, docstrings (`delegate --worktree`) | Engine research: reading U3-SDK source to learn what the game really does |
| Boilerplate that follows an existing file: a second command, a test scaffold, a new generator case (`delegate`, with the example in `--file`) | Architecture, new systems, tricky bugs, anything with cross-file reasoning beyond ~25K tokens |
| First-pass review: `review` of `.dat` files, `vision --json` on screenshots/renders/icons | Saves, backups, game launch and input (`um win`), Unity builds, installs |
| Drafts: commit messages, field-note drafts from `MODLOG.md`, changelogs (`chat --file`) | Git commits/PRs, publishing, anything sent outside this machine |
| Questions about a folder you would otherwise read whole (`delegate --plan`) | Final verification of every local result |

**How to delegate well:**
- **Write the task like a brief for a junior who starts cold.** Give exact paths, the pattern to copy (pass it
  with `--file`), what "done" looks like, and the command that checks it. Small, closed tasks succeed; open
  ones wander.
- **Isolate edits.** Use `--worktree` for multi-file edits in a git repo (Cline works in a detached worktree), or
  point `--cwd` at a scratch copy. The default rules forbid touching the game, saves, git history and anything
  outside `--cwd`.
- **Verify, never trust.** The report lists changed files; read the diff (`git diff --stat`, then the hunks
  that matter) and run the real check (tests, `u3_sdk_tool.py validate`, the build, the game). "verified: true"
  in the model's summary is not verification.
- **Know when not to.** Skip delegation when the task takes Claude a couple of tool calls, or when reviewing
  the result would cost more than doing it. If the model fails twice on the same task, do it yourself and note
  why in `MODLOG.md`.
- **Pick the model by task.** The 9B (default, 32K, ~57 tok/s) handles edits, digests and reviews. For harder
  delegated code, load the 35B-A3B (`um local load qwen/qwen3.6-35b-a3b --context 32768`, needs ~22 GB free RAM,
  so not while Unity or the game runs) and pass `--model qwen/qwen3.6-35b-a3b`.
- **Never run local jobs while the game is being measured** on this 8 GB GPU: LM Studio holds ~7.5 GB of VRAM.
  Unload first (`um local unload --all`) before Unity builds and game sessions, and reload afterwards.
- **What it records.** Each `delegate` and `digest` run is added to the ledger (`~/.unturned-modder/offload.jsonl`,
  or `$UM_OFFLOAD_LEDGER`): model, seconds, local tokens, changed files. Cline transcripts go to
  `~/.cline/unturned-modder/runs/`, which is isolated from the VS Code extension's `~/.cline/data`.

## Cline (VS Code extension and CLI) on LM Studio
- **Setup:** set Cline's provider to LM Studio, base URL `http://localhost:1234` (the default), model
  `qwen/qwen3.5-9b`, for both Plan and Act mode.
- **Context:** Cline's system prompt plus tools is about 8K tokens before any file is read, and reading one
  600-line file took a task to about 26K. That's why the 9B runs at **32K**; at 16K, LM Studio would silently
  truncate the middle of the conversation. In Cline's settings, set the context window to 32768 to match, so
  Cline compacts before LM Studio has to truncate.
- **Headless runs from the workflow** use `um local delegate`, which passes `-P lmstudio -m <model> --json
  --data-dir ~/.cline/unturned-modder` (no `cline auth` needed; verified with Cline CLI 3.0.76: a one-line bug
  fix took 24 s and 6 turns, about 24K local tokens, with the changed file reported from `git status`).
- **Smoke test** (headless, shares `~/.cline` with the extension):
  - `npm i -g cline`, then
    `cline -P lmstudio -c <scratch dir> --json "fix the bug in calc.py and run it"`.
  - Verified: native tool calls (read_files, editor, run_commands), 37 s.
  - A Plan-mode summary of `u3_sdk_tool.py` was correct at a 26K prompt with no truncation.

## Rules
- **Advisory only.** Model output is advisory. The validator, `Logs/Client.log` and the running game are the
  authority. A 4B VLM will invent "missing animation" findings; confirm every claim before acting on it.
- **Screenshots.** Capture them with `um win shot --scale 0.5` (smaller images are faster and stay under the
  20 MB limit).
- **What you send.** Never send game binaries, decompiled code, extracted game assets, saves or API keys to any
  model. History files replace images with `[image omitted]`.
- **Safety.** Never use a model to help bypass BattlEye or to build multiplayer cheats.

## Troubleshooting
| Symptom | Fix |
|---|---|
| `Cannot reach LM Studio` | `lms server start`; check `LM_STUDIO_BASE_URL` |
| `No VLM available` | `lms get` a vision model (e.g. a Qwen 3.5 VL/VLM build), then retry |
| Empty answer / "hit max_tokens" | Drop or raise `--max-tokens` (reasoning tokens count) |
| First call very slow | JIT load; preload with `load <id>` |
| HTTP 401 | Set `LM_API_TOKEN` |
