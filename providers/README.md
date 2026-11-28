# providers

[`registry.json`](registry.json) is the single source of truth for every AI integration:

- `plugin`: name, display name, version, description, author, keywords, default prompts
- `mcpServers`: each MCP server once (URL, key variable, purpose)
- `capabilities`: the groups providers are sorted into (agent, assistant, local, inference, generic)
- `providers`: one entry per tool, with status (`supported`, `instructions-only`, `planned`), where it reads
  instructions, skills and MCP config, and how to install it

```bash
um providers list     # providers by capability
um providers sync     # write every generated file
um providers check    # fail if anything is stale (CI and tests run this)
```

The rendered table is [`../docs/providers.md`](../docs/providers.md); the renderers are in
[`../um/providers.py`](../um/providers.py).
