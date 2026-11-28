# The agent team

A three-agent team for mods that take days. Each file is a Claude Code agent definition (front matter and a
system prompt); other agents can read them as role descriptions.

| Agent | Role |
|---|---|
| [`mod-orchestrator`](../../agents/mod-orchestrator.md) | Supervisor: plans, runs the two workers, verifies their claims, reports to the user |
| [`mod-game-worker`](../../agents/mod-game-worker.md) | The only agent that touches the running game: build, deploy, launch, measure, fix |
| [`mod-offline-worker`](../../agents/mod-offline-worker.md) | Never touches the game: studies references, designs, writes generators and tests them against stubs |

Run the orchestrator as the main session so it can spawn the workers. Claude Code loads `agents/` only from a
plugin: in a clone use `claude --plugin-dir . --agent mod-orchestrator`, installed `claude --agent mod-orchestrator`.
How this fits with local models: [multi-agent.md](multi-agent.md).
