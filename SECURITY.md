# Security

## Reporting a vulnerability
Please report security problems privately, not in a public issue or pull request. Use **Report a
vulnerability** on the repository's **Security** tab (GitHub's private vulnerability reporting). If that button
isn't there, open an issue that asks for a private contact and leave the details out.

This is a private repository, maintained by Mosberg. There are no release branches: fixes land on
`main`. Problems in the code inherited from upstream may also exist in
[rehan-remade/universal-modder](https://github.com/rehan-remade/universal-modder); report them there as
well.

## What's in scope
The code in this repository: the `um` CLI (`bin/um`, `um/`, the PowerShell tools in `um/ps1/`), `scripts/`,
`unity/`, the VS Code extension (`extension/`), the hooks, the generated agent configs and the example mods. The parts where a bug matters most:
- **Secrets.** `um fal` reads `FAL_KEY` from the environment, the key `um fal key set` stored (the desktop
  keyring on Linux, `~/.secrets/fal-key` elsewhere) or a `.env` file, and the agent configs pass `FAL_KEY` to
  the fal MCP server. A way for `um` to leak it, or a common key format that `um kb check` and
  `um publish check` miss, is in scope.
- **Local input and processes.** `um win` drives real input on Windows and kills processes by PID. Input that
  reaches a window other than the target game, or a kill that hits the wrong process, is in scope.
- **The Unturned toolchain.** `scripts/lmstudio_tool.py` talks to a local LM Studio server
  (`LM_STUDIO_BASE_URL`, `LM_API_TOKEN`). A way for it to send files, saves or keys you didn't pass, or to
  leak the token, is in scope. So is `scripts/u3_sdk_tool.py install`/`launch` writing outside `Sandbox/` or starting
  `Unturned_BE.exe`, and the Unity bridge writing outside the selected folder.
- **The Minecraft passthrough examples' links** (GTA V, Outer Wilds) listen on `127.0.0.1:25599` without a token,
  by design (see their READMEs), so any program on the machine can use them. A way to reach one from another machine
  or from a web page is in scope.

Out of scope: problems in the tools and services `um` calls or downloads (fal, ComfyUI, ffmpeg, Blender, mod
loaders, ReShade, ScriptHookV). Please report those upstream. Requests to get past a game's anti-cheat, DRM or
ownership checks are out of scope too: this project doesn't do that (see `CONTRIBUTING.md`).
