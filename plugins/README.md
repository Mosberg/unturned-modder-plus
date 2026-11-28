# plugins

Provider plugins that need code of their own. Providers that only need config are generated from
[`../providers/registry.json`](../providers/registry.json) instead (see [`../docs/providers.md`](../docs/providers.md)).

| Plugin | What |
|---|---|
| [`opencode/`](opencode/) | OpenCode plugin: exposes `um` as one passthrough tool and registers the fal MCP server |

The VS Code extension is in [`../extension/`](../extension/).
