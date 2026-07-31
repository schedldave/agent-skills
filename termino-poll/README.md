# termino-poll

Create a [termino.gv.at](https://www.termino.gv.at/meet/) **Terminumfrage**
(meeting poll, Doodle-style). Two implementations ship in this folder:

| Variant | Driver | When to pick it |
|---|---|---|
| [`openclaw/`](./openclaw/) | Playwright Python script | Headless / batchable, fastest, config-file driven |
| [`claude-code/`](./claude-code/) | `mcp__Claude_in_Chrome__*` tools | No extra runtime to install, user can watch the form fill live |

Both share the same intake flow (title, location, inviter, email,
description, dates + slots) and document the same form quirks. The agent
gathers the meeting info from the user, dry-runs the form, lets the user
verify, and only then submits the poll.

> [termino.gv.at](https://www.termino.gv.at/meet/) is run by the Austrian
> federal computing centre (BRZ) and lets anyone create a public meeting
> poll without an account. The admin link is e-mailed to the inviter.

## Demo

The screenshot below is the dry-run output for the [Pirate Crew example
config](#using-the-script-directly-without-an-agent) further down — three
dates, 2–3 slots each, default options.

![filled form, dry-run](./screenshots/filled-form.png)

## Triggers

The skill auto-triggers when the user asks for things like

- "mach mir eine Termino-Umfrage / Terminabstimmung für …"
- "Doodle auf termino.gv.at für …"
- mentions a `termino.gv.at/meet/` URL
- pastes a list of dates + time slots to coordinate

## Information the skill collects

| Field | Example |
|---|---|
| Title | `Pirate Crew — Treasure-Map Workshop` |
| Location | `Captain's Quarters (Online via Discord)` |
| Inviter name | `Captain Blackbeard` |
| Inviter email | `captain@example.org` (admin link recipient — *not* shown to participants) |
| Description | invitation text, rendered as-is in the poll |
| Slots | dict of `{date → [time-string, …]}` (slot strings are free-form) |
| Options | `yesnomaybe` (default on), `allowcomment` (on), `require_email` (off) |

## Workflow (built into both variants)

1. **Collect** the fields above in one short conversation turn.
2. **Dry-run** — fill the form, screenshot it, *do not submit*.
3. **Confirm** — show the screenshot to the user, wait for explicit go-ahead.
4. **Submit** — re-run / click Save. Return:
   - **share URL** → for participants (no authkey)
   - **admin URL** → for the inviter (contains `?authkey=…` — do not share)
   - **edit URL** → direct deep-link to the edit form
   - **CSV export URL** → download responses

This dry-run-then-confirm flow is deliberate: a submitted poll is publicly
reachable at its share URL and triggers an email to the inviter.

## Install — OpenClaw

```bash
# clone the repo
git clone https://github.com/schedldave/agent-skills.git ~/src/agent-skills

# copy into openclaw's workspace skills dir
cp -r ~/src/agent-skills/termino-poll/openclaw \
      ~/.openclaw/workspace/skills/termino-poll
```

Then restart your OpenClaw host (or run the skill rescan). The skill will
appear as `openclaw-skills:termino-poll`; verify with
`openclaw skills list | grep termino`.

> **Do not install into `~/.npm-global/lib/node_modules/openclaw/skills/`, and
> do not symlink.** That directory belongs to the npm package — the update to
> `2026.7.1-2` deleted a skill installed there. Symlinking into the workspace
> does not work either: OpenClaw's skill discovery does not follow symlinked
> skill directories, and the skill disappears from `openclaw skills list`
> without an error. Copy, and re-copy after pulling.

### Runtime dependency

Playwright + chromium must be available on the host that executes the script:

```bash
pip install playwright
playwright install chromium
```

## Install — Claude Code

```bash
git clone https://github.com/schedldave/agent-skills.git ~/src/agent-skills
mkdir -p ~/.claude/skills
ln -s ~/src/agent-skills/termino-poll/claude-code \
      ~/.claude/skills/termino-poll
```

Restart Claude Code; the skill appears in the available-skills list as
`termino-poll`.

### Runtime dependency

The "Claude in Chrome" MCP server has to be installed and the user has to
have a Chrome browser connected — the skill drives the page through
`mcp__Claude_in_Chrome__*` tools.

## Install — Cowork

Zip the `claude-code/` folder with a `.skill` extension and open it in
Cowork:

```bash
cd ~/src/agent-skills/termino-poll/claude-code
zip -r ../../termino-poll.skill .
open ../../termino-poll.skill   # or drag into the Cowork window
```

Click **Save skill** in the install card. Same Chrome MCP dependency as the
Claude Code variant.

## Install — Codex / others

Not yet packaged. The Playwright script (`openclaw/scripts/termino_poll.py`)
is self-contained — drop it into your agent's `scripts/` directory and
adapt either SKILL.md to the host's expected format.

## Using the script directly (without an agent)

Build a JSON config:

```json
{
  "title":       "Pirate Crew — Treasure-Map Workshop",
  "location":    "Captain's Quarters (Online via Discord)",
  "inviter":     "Captain Blackbeard",
  "email":       "captain@example.org",
  "description": "Ahoy mateys! Gatherin' the crew for a treasure-map drawin' workshop. Bring yer finest quill, a scrap of parchment, and at least one rumor of buried gold. Vote for a slot that suits ye and we'll plot our X marks the spot together. — Cap'n Blackbeard",
  "yesnomaybe":   true,
  "allowcomment": true,
  "require_email": false,
  "days": [
    {"day": 4,  "month": 7, "year": 2026,
     "slots": ["18:00 - 19:00", "19:00 - 20:00"]},
    {"day": 11, "month": 7, "year": 2026,
     "slots": ["18:00 - 19:00", "19:00 - 20:00", "20:00 - 21:00"]},
    {"day": 18, "month": 7, "year": 2026,
     "slots": ["18:00 - 19:00", "19:00 - 20:00"]}
  ]
}
```

Then:

```bash
# dry-run — fills form, screenshots to /tmp/termino_filled.png, no submit
python3 openclaw/scripts/termino_poll.py config.json

# submit for real
python3 openclaw/scripts/termino_poll.py config.json --submit
```

The script prints a JSON result with `share_url`, `admin_url`, `edit_url`,
`csv_url`, `node_id`, and screenshot paths.

## Form quirks (documented in both SKILL.md files)

termino.gv.at is built on Drupal — both variants ship with the same set of
non-obvious workarounds:

- **AJAX vs `networkidle`** — adding rows/columns triggers Drupal AJAX that
  doesn't always flip the page into a network-idle state. Poll the DOM
  count after each click instead of relying on `wait_for_load_state`.
- **Row keys are unstable** — once a row gets touched by AJAX, its bracket
  key in the form input name flips from `new:N` to an epoch-second
  timestamp; multi-month date jumps additionally race with the AJAX redraw.
  Address each row via DOM position
  (`table#poll-choice-table tbody tr:nth-child(N)`) rather than by
  bracket-key.
- **Overshoot** — the row-add sometimes adds one extra blank row on the
  last click. Trim it via `input[value='Diesen Tag entfernen']`.
- **Empty time fields contain `__:__->__:__`** (claude-code variant only:
  the input-mask plugin fills empties with the mask string, which the
  server then rejects as `"This is no appropriate time value."` Clear them
  to `""` immediately before submitting.
- **Antibot guard** (claude-code variant only): `form.submit()` /
  `form.requestSubmit()` bounce to `/meet/antibot`. Always submit via a
  real click on the Save button.
- **Hidden "Vielleicht" checkbox** — it lives inside the collapsed
  "Weitere Optionen" / "Settings" section; expand first.
- **Datenschutz** — mandatory; both variants always check it.

If termino.gv.at re-skins, those workarounds are the parts most likely to
break.

## License

MIT — see the [repo root LICENSE](../LICENSE).
