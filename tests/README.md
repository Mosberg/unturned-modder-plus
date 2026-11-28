# tests

pytest suite for the CLI (`um/`), the standalone scripts (`scripts/`) and the repo's own invariants.

```bash
uv run --with pytest pytest -q tests
```

| File | Covers |
|---|---|
| `test_um.py` | most CLI groups, the knowledge base, publish lint, hooks, provider generation, skill mirrors |
| `test_script_tools.py` | `u3_sdk_tool.py` and `lmstudio_tool.py` |
| `test_opencode_plugin.py` | the OpenCode plugin lists every CLI group |
| `test_kb_*.py`, `test_fal_key.py`, `test_iw.py`, `test_sprixen.py`, `test_voidless.py`, `test_win_*.py`, `test_encoding.py` | focused regressions per module |

Tests that need Windows, Git Bash or ffmpeg skip themselves elsewhere.
