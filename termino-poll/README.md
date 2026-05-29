# termino-poll

Create a [termino.gv.at](https://www.termino.gv.at/meet/) **Terminumfrage**
(meeting poll, Doodle-style) by driving the public form with Playwright. The
agent gathers the meeting info from the user, dry-runs the form, lets the
user verify a screenshot, and only then submits the poll.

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

## Workflow (built into the skill)

1. **Collect** the fields above in one short conversation turn.
2. **Dry-run** — fill the form, screenshot it, *do not submit*.
3. **Confirm** — show the screenshot to the user, wait for explicit go-ahead.
4. **Submit** — re-run with `--submit`. Return:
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

# symlink into openclaw's skills dir
ln -s ~/src/agent-skills/termino-poll/openclaw \
      ~/.npm-global/lib/node_modules/openclaw/skills/termino-poll
```

Then restart your OpenClaw host (or run the skill rescan). The skill will
appear as `openclaw-skills:termino-poll`.

### Runtime dependency

Playwright + chromium must be available on the host that executes the script:

```bash
pip install playwright
playwright install chromium
```

## Install — Claude Code / Codex / others

Not yet packaged. The script (`openclaw/scripts/termino_poll.py`) is
self-contained — drop it into your agent's `scripts/` directory and adapt
the `SKILL.md` frontmatter to the host's expected format.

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

## Form quirks (documented in `SKILL.md`)

termino.gv.at is built on Drupal — the script has several non-obvious
workarounds that you would otherwise have to rediscover:

- **AJAX vs `networkidle`** — adding rows/columns triggers Drupal AJAX that
  doesn't always flip the page into a network-idle state. The script polls
  the DOM count after each click instead of relying on `wait_for_load_state`.
- **Row keys are unstable** — once a row gets touched by AJAX, its bracket
  key in the form input name flips from `new:N` to an epoch-second
  timestamp; multi-month date jumps additionally race with the AJAX redraw.
  The script addresses each row via DOM position
  (`table#poll-choice-table tbody tr:nth-child(N)`) rather than by
  bracket-key in the input name.
- **Overshoot** — the row-add sometimes adds one extra blank row on the
  last click. The script trims it via `input[value='Diesen Tag entfernen']`.
- **Hidden "Vielleicht" checkbox** — it lives inside the collapsed
  "Weitere Optionen" section; the script expands and uses `force=True`.
- **Datenschutz** — mandatory; the script always checks it.

If termino.gv.at re-skins, those workarounds are the parts most likely to
break.

## License

MIT — see the [repo root LICENSE](../LICENSE).
