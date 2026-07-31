# agent-skills

Reusable [agent skills](https://docs.claude.com/en/docs/build-with-claude/agent-skills) — packaged workflows that extend AI coding agents with domain-specific knowledge, scripts, and references.

Each skill lives in its own top-level folder and ships per-platform variants
underneath (`openclaw/`, `claude-code/`; `codex/` may follow).

## Skills

| Skill | What it does | Platforms |
|---|---|---|
| [termino-poll](./termino-poll/) | Create a meeting poll on [termino.gv.at](https://www.termino.gv.at/meet/). Doodle-style scheduling, no login required for polls. | `openclaw`, `claude-code` |

## Repository layout

```
agent-skills/
├── README.md                  ← you are here
├── LICENSE                    ← MIT
└── <skill>/
    ├── README.md              ← skill-level docs (install, usage, demos)
    ├── screenshots/           ← optional, embedded in skill README
    └── <platform>/            ← e.g. openclaw, claude-code, codex
        ├── SKILL.md
        └── scripts/
```

## Installing a skill

See each skill's own README for platform-specific install steps. The common
pattern for OpenClaw:

```bash
# clone or pull this repo somewhere
git clone https://github.com/schedldave/agent-skills.git ~/src/agent-skills

# copy into your openclaw *workspace* skills dir
cp -r ~/src/agent-skills/<skill>/openclaw \
      ~/.openclaw/workspace/skills/<skill>
```

> **Copy, and into the workspace — not a symlink, not the npm package.**
> Installing into `~/.npm-global/lib/node_modules/openclaw/skills/` puts the
> skill inside the npm package, where the next `openclaw` update deletes it
> without warning. And OpenClaw's skill discovery does not follow symlinked
> skill directories — a symlinked skill silently fails to appear in
> `openclaw skills list`. Re-run the copy after pulling this repo.

For Claude Code / Cowork, copy the `<skill>/claude-code/` folder into
`~/.claude/skills/<skill>/` (Claude Code) or zip it as `<skill>.skill` and
install through the Cowork UI.

Restart the agent host (or rescan skills) and the skill should be invocable.

## Adding a new skill

1. Create `<skill-name>/<platform>/SKILL.md` with YAML frontmatter (`name`, `description`).
2. Add a script under `<skill-name>/<platform>/scripts/` if you need deterministic execution.
3. Write a `<skill-name>/README.md` explaining install, triggers, and example usage.
4. Add a row to the table above.

Skill-format reference: [Anthropic AgentSkills docs](https://docs.claude.com/en/docs/build-with-claude/agent-skills).

## License

MIT — see [LICENSE](./LICENSE).
