# scripts

Standalone tools with **no third-party dependencies** (Python 3.10+ stdlib). They run on their own, so another
workspace can copy a single file, and `um` wraps them as pass-through groups.

| Script | `um` group | What |
|---|---|---|
| [`u3_sdk_tool.py`](u3_sdk_tool.py) | `um u3` | Unturned/U3-SDK: `doctor`, `init`, `ids`, `validate`, `bundle`, `install`, `log`, `launch` (never `Unturned_BE.exe`) |
| [`lmstudio_tool.py`](lmstudio_tool.py) | `um local` | LM Studio and Cline: `doctor`, `models`, `load`/`unload`, `chat`, `vision`, `review`, `bench`, `tune`, `presets`, `delegate`, `digest`, `savings` |

Each exposes `build_parser()` and `main(argv)`. Tests: `tests/test_script_tools.py`. Workflows: the
`unturned-u3-sdk` and `lmstudio` skills.
