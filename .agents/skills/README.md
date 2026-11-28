# Skills

Every skill lives here once, in the [Agent Skills](https://agentskills.io) format (`<name>/SKILL.md` with
front matter, optional `references/`). `um providers sync` mirrors this folder into `.claude/skills/` and
`.agents/skills/`; never edit the mirrors.

## Unturned core

| Skill | Use it for |
|---|---|
| [`unturned-u3-sdk`](unturned-u3-sdk/SKILL.md) | Unturned content with the U3-SDK: routes, `.dat`/`.asset` syntax, prefabs and layers, animals, masterbundles, offline testing (`um u3`) |
| [`lmstudio`](lmstudio/SKILL.md) | Local LLM/VLM work and offloading to LM Studio and Cline (`um local`) |

## The modding loop

| Skill | Use it for |
|---|---|
| [`mod-any-game`](mod-any-game/SKILL.md) | The end-to-end method, from idea to verified in game; engine playbooks in `references/engines/` |
| [`game-recon`](game-recon/SKILL.md) | Install, engine, anti-cheat, loaders and route, written to `MODDING_PLAN.md` |
| [`game-research-websearch`](game-research-websearch/SKILL.md) | Archive-aware research on the open web |
| [`reverse-engineering`](reverse-engineering/SKILL.md) | Decompilers, file formats, memory, render passes |
| [`asset-pipeline`](asset-pipeline/SKILL.md) | Art to what the engine loads: sprites, sheets, 3D-to-sprite |
| [`fal-assets`](fal-assets/SKILL.md) | Generated art, 3D, audio and video through fal |
| [`game-automation`](game-automation/SKILL.md) | Launch, see and drive the real game; scripted test scenes |
| [`showcase-video`](showcase-video/SKILL.md) | Record and cut a showcase clip |
| [`publish-mod`](publish-mod/SKILL.md) | Pre-release lint, README, credits, upload |
| [`share-field-notes`](share-field-notes/SKILL.md) | Search and contribute to `knowledge/` |

## Specialised

| Skill | Use it for |
|---|---|
| [`port-a-mod`](port-a-mod/SKILL.md) | Port an existing mod to a newer game version or loader |
| [`mashup-mods`](mashup-mods/SKILL.md) | Cross-game mashups and total conversions |
| [`blitz3d-decomp`](blitz3d-decomp/SKILL.md) | Blitz3D games to readable source |
