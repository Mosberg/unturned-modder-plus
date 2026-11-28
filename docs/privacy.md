# Privacy

Unturned Modder runs on your machine. It has no server of its own, no telemetry and no analytics. It sends data
only when you (or your agent) run a command that needs a remote service, and only to that service.

| When | Sent to | What |
|---|---|---|
| `um fal ...`, the fal MCP server | fal (`mcp.fal.ai`, `api.fal.ai`, `rest.fal.ai`, `queue.fal.run`, `*.fal.media`) | your prompts and input files, with your `FAL_KEY`. See fal's privacy policy |
| `um sprixen ...`, `um voidless ...` | Sprixen (`api.sprixen.com`), Voidless (`api.voidless.dev`, `cdn.voidless.dev`) | prompts and input images, with your API key |
| `um kb search/sync`, `um win setup`, `um kb pr` | GitHub (`github.com`, `api.github.com`, `raw.githubusercontent.com`) | requests for the public knowledge index and downloads; `kb pr` opens a pull request as you, after asking |
| `um local ...` | LM Studio on `localhost:1234` | prompts and files you pass; stays on your machine |
| `um comfy ...` | ComfyUI on `127.0.0.1:8188` | prompts and workflows; stays on your machine |

Stored locally: API keys (`um fal key set`: the desktop keyring on Linux, `~/.secrets/fal-key` elsewhere), save
backups and the local-offload ledger (`~/.unturned-modder/`), and Cline's data for `um local delegate`
(`~/.cline/unturned-modder/`). Delete those folders to remove them.

The tools never send game binaries, decompiled code, saves or keys to a model, and `um publish check` blocks
them from being published.
