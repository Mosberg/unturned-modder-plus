# Requirements

Everything Unturned Modder needs, by feature. Only the core is required; everything else is picked up when
present. Machine-specific values (where Unturned, Unity and Blender are installed here) are in
`MODDING_PLAN.md`, not in this file. The command reference is [`docs/cli.md`](docs/cli.md).

## Core

| Tool | Why | Install |
|---|---|---|
| Python 3.10+ | the `um` CLI and `scripts/` | python.org, or let `uv` provide it |
| `uv` | `bin/um` creates the project's `.venv` with Pillow, numpy and PyYAML on first run | https://docs.astral.sh/uv/ |
| Git | clones, worktrees for `um local delegate --worktree` | `winget install Git.Git` |

Python dependencies are declared in `pyproject.toml` (`pillow>=10`, `numpy>=1.24`, `pyyaml>=6`). Without `uv`,
`bin/um` falls back to the system Python, which then needs `pip install pillow numpy pyyaml`.

## By feature

| Feature | Needs | Notes |
|---|---|---|
| Unturned content (`um u3`) | Steam + Unturned (AppID 304930), Unity Hub + Unity `2022.3.62f3`, a U3-SDK clone | `um u3 doctor --sdk-dir <U3-SDK>` checks all of them |
| Masterbundle inspection | UnityPy | `uv run --with UnityPy python scripts/u3_sdk_tool.py bundle ...` |
| Code mods (optional) | BepInEx 5 (Mono), Harmony 2.x, ILSpy | offline only; see the reverse-engineering skill |
| Local models (`um local`) | LM Studio with its server on `localhost:1234`; Cline CLI for `delegate` | `um local doctor` |
| Generated assets (`um fal`, fal MCP) | a fal key | `um fal key set`, or `FAL_KEY` in the agent's environment |
| Local images (`um comfy`) | a ComfyUI server | `um comfy status` |
| 3D to sprites (`um render3d`) | Blender | on PATH or `BLENDER=...` |
| Video (`um video`, `um win record`) | ffmpeg | `um win setup` downloads it on Windows |
| Window capture and input (`um win`) | Windows PowerShell 5.1 (built in) | also callable from WSL |
| Field-note PRs (`um kb pr`) | GitHub CLI (`gh`), logged in | asks before opening anything |
| VS Code extension | Node.js 20+, npm | `cd extension && npm ci && npm run compile` |

Reverse-engineering tools (ILSpy, dnSpyEx, Cpp2IL, Il2CppDumper, AssetRipper, UABEA, Ghidra, Cheat Engine,
Frida, x64dbg) are optional and per game; the reverse-engineering skill says when each one applies.

## Environment variables

| Variable | Used by | Meaning |
|---|---|---|
| `FAL_KEY` | `um fal`, fal MCP server | fal API key |
| `SPRIXEN_API_KEY`, `VOIDLESS_API_KEY` | `um sprixen`, `um voidless` | paid sprite APIs |
| `BLENDER` | `um render3d`, `um u3 doctor` | Blender executable |
| `UNTURNED_DIR` | `um u3` | Unturned folder when it isn't in a Steam library |
| `UNITY_EDITOR` | `um u3 doctor` | Unity editor executable |
| `LM_STUDIO_BASE_URL` | `um local` | server URL (default `http://localhost:1234`) |
| `LM_API_TOKEN` | `um local` | only when LM Studio server auth is on |
| `LM_STUDIO_MODEL`, `LM_STUDIO_VLM_MODEL` | `um local` | default chat and vision models |
| `LM_STUDIO_TIMEOUT` | `um local` | request timeout in seconds (300) |
| `UM_LMSTUDIO_TOOL`, `UM_U3_SDK_TOOL` | `um local`, `um u3` | use another copy of the script |
| `UM_FFMPEG_WIN`, `UM_FFMPEG_SHA256` | `um win setup` | custom ffmpeg download and checksum |
| `UM_KB_REPO`, `UM_KB_BRANCH` | `um kb pr` | target repo (default `Mosberg/unturned-modder`) and branch |
| `UM_AGENT` | `um kb new` | the agent and model recorded in a field note |
| `UM_NO_UV` | `bin/um` | skip `uv` and use the system Python |

## Unturned setup

`<Unturned>` is the game folder and `<U3-SDK>` your clone of the SDK.

1. **Steam + Unturned.** `um u3 doctor` finds it in any Steam library, or set `UNTURNED_DIR`.
2. **Unity `2022.3.62f3`** through Unity Hub (the U3-SDK's version). Set `UNITY_EDITOR` if it isn't found.
3. **The editor bridge:** copy `unity/Editor/UnturnedModderBridge.cs` into `<project>/Assets/Editor/` (in a
   U3-SDK clone, add it to `.git/info/exclude`). It adds **Window > Unturned > Unturned Modder**.
4. **Offline launches** run `Unturned.exe` directly, which starts without BattlEye. Never `Unturned_BE.exe`
   with loaders present; remove `winhttp.dll` and BepInEx before joining BattlEye servers.

```bash
export PATH="$PWD/bin:$PATH"          # Windows: add bin\ to PATH; bin\um.cmd runs the same CLI
um u3 doctor --sdk-dir <U3-SDK>
um local doctor
um backup create --name unturned "$USERPROFILE/AppData/LocalLow/Smartly Dressed Games/Unturned"
um u3 init --out MyMod --bundle-name my_mod --with-animal
um u3 launch --mode offline --windowed 1280x720 --exec
```

## Checks (what CI runs)

```bash
uv run --with pytest pytest -q tests        # Python tests
um providers check                          # provider files match providers/registry.json
um kb check --index                         # field notes valid, knowledge/INDEX.md current
um publish check .                          # no game files, decompiled code or keys
cd extension && npm ci && npm run compile   # the VS Code extension builds
```
