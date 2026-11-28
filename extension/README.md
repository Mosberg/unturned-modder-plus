# Unturned Modder for VS Code

A thin command-palette front end for the `um` CLI. Every command runs the same launcher a human or an agent
would (`uv run --project <repo> python -m um ...`), passing arguments as an argv array so nothing goes through
a shell.

| Command (palette: "Unturned Modder: ...") | Runs |
|---|---|
| Doctor (Unturned, U3-SDK, LM Studio) | `um u3 doctor [--sdk-dir]`, `um local doctor` |
| Validate a Mod Folder | `um u3 validate --dir <folder> --vanilla` |
| Search the Knowledge Base | `um kb search <query>` |
| Open a Skill | opens `skills/<name>/SKILL.md` |
| Digest a File with the Local Model | `um local digest <file> --grep ...` |
| Delegate a Task to Cline on LM Studio | `um local delegate <spec> --cwd <repo> --worktree` |
| Show Local Offload Savings | `um local savings` |
| Sync Provider Configs | `um providers sync` |
| Run All CI Checks | `um providers check`, `um kb check --index`, `um publish check .` |

Settings: `unturnedModder.root` (the clone; default the workspace folder with `providers/registry.json`) and
`unturnedModder.sdkDir` (your U3-SDK clone).

## Build

```bash
cd extension
npm ci
npm run compile          # out/extension.js
npx @vscode/vsce package --no-dependencies --allow-missing-repository   # unturned-modder-<version>.vsix
code --install-extension unturned-modder-*.vsix
```

Press F5 in VS Code with this folder open to start an Extension Development Host. The version follows
`providers/registry.json` (`um providers sync`).
