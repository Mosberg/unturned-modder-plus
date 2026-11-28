# um

The Python CLI. [`cli.py`](cli.py) lists the groups in `GROUPS`; each group is one module with
`register(sub)` and a docstring that is its `--help`. The generated reference is [`../docs/cli.md`](../docs/cli.md).

| Module(s) | Group(s) |
|---|---|
| `scan.py` | `um scan`: installs, engine, runtime, anti-cheat, loaders, saves, routes |
| `u3.py`, `local.py`, `_scripts.py` | `um u3`, `um local`: pass-through to `scripts/` |
| `providers.py` | `um providers`: generates every provider's files from `providers/registry.json` |
| `kb.py` | `um kb`: the knowledge base |
| `fal.py`, `comfy.py`, `sprixen.py`, `voidless.py` | asset generation |
| `sprite.py`, `render3d.py`, `blender/` | 2D pipeline, GLB to sprite frames |
| `win.py`, `ps1/` | Windows capture, input, launch, processes (PowerShell 5.1 with embedded C# 5) |
| `video.py`, `fonts/` | showcase editing |
| `backup.py`, `publish.py` | save snapshots, pre-release lint |
| `fastfile.py`, `iwi.py`, `weapon.py` | Call of Duty 4 / World at War tools (from upstream) |
| `common.py` | shared helpers (data folders, downloads, keys) |
