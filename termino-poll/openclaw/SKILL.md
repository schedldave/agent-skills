---
name: termino-poll
description: Create an Austrian termino.gv.at Terminumfrage (meeting poll, doodle-like) via Playwright automation. Use when the user wants a poll/Terminabstimmung at termino.gv.at, asks for a "Doodle but Austrian", or needs to coordinate dates/times across multiple people. Returns share + admin URLs. NO login required (only for booking lists).
---

# termino-poll — create a Terminumfrage via Playwright

The skill wraps the working flow against the Drupal-based form at
`https://www.termino.gv.at/meet/de/node/add/meetingpoll`. Polls (not booking
lists) are creatable anonymously; an admin link is e-mailed to the inviter.

## Triggers

- "Erstell mir eine Termino-Umfrage / Terminabstimmung …"
- "Mach mir eine Doodle-Umfrage auf termino.gv.at"
- Any URL on `termino.gv.at/meet/`
- A list of dates + slot ranges to coordinate across people

If the user asks for *Doodle / Nuudel / DFN-Terminplaner* without naming
termino, ask which tool they want before reaching for this skill.

## Information to gather (ask in one short message)

Required:
1. **Title** (Abstimmungstitel)
2. **Location** (Ort) — free text, e.g. "Online via Teams", "Office, Room 3.05"
3. **Inviter name** (Wer lädt ein)
4. **Email** (admin link goes here — only the inviter sees it)
5. **Slots** — a list of dates with 1 h (or arbitrary) time-string slots per date
6. **Description** (Beschreibung) — invitation text; often the user has it pre-written

Optional defaults (apply unless user opts out):
- `yesnomaybe=true` — show the "Vielleicht" option
- `allowcomment=true` — allow comments
- `require_email=false` — don't force voters to enter email
- `notify_on_answers=true` — termino pre-checks this and mails the inviter on
  *every* answer; suggest `false` when the poll goes to a large group
- Datenschutz is mandatory and gets checked automatically

If the user just gives "1 h slots between 12 and 15", expand to
`["12:00 - 13:00", "13:00 - 14:00", "14:00 - 15:00"]`. The slot strings are
free text and rendered as-is in the poll — pick a consistent format.

## Workflow

**Always dry-run first, then ask for explicit go-ahead.** A submitted poll
is publicly visible at its share URL and triggers an email to the inviter.

1. Build a config JSON (see schema in `scripts/termino_poll.py` docstring).
2. Dry-run:
   ```bash
   python3 {baseDir}/scripts/termino_poll.py /tmp/termino_cfg.json
   ```
   This fills the form, screenshots to `/tmp/termino_filled.png`, and exits
   without submitting. Show the screenshot to the user via `MEDIA:` so they
   can verify dates/times/options before commit.
3. After explicit "go" / "submit" / "passt so": re-run with `--submit`. The
   script prints a JSON result with `share_url`, `admin_url`, `edit_url`,
   `csv_url`, and `node_id`. Give the user:
   - **Share URL** (`/meet/p/…`, no authkey) — for participants
   - **Admin URL** (`/meet/de/p/…?authkey=…`) — the inviter's "master link"
     (also sent by email). Warn not to share this one.
   - **CSV export URL** — for downloading responses later

## Form quirks (handled by the script — read only when debugging)

- **Grow strategy**: clicking "Tag hinzufügen" / "Zeitspalte hinzufügen"
  triggers a Drupal AJAX request that does *not* always trigger
  `networkidle`. The script polls the DOM count after each click instead.
- **Row keys are unstable**: when a row gets refreshed by AJAX, its
  bracketed key in the input name changes from `new:N` to an epoch-second
  timestamp. Multi-month date jumps can also race with the AJAX redraw and
  leave row 0's `sugg:0` unfilled. The script side-steps this by addressing
  rows via DOM position (`table#poll-choice-table tbody tr:nth-child(N)`)
  rather than by bracket-key in the input name.
- **Overshoot**: the row-add sometimes adds an extra blank row on the
  final click; the script trims it by clicking
  `input[value='Diesen Tag entfernen']` on the last row.
- **Hidden "Vielleicht" checkbox**: it lives inside the collapsed "Weitere
  Optionen" section. Expand the section, then check with `force=True`.
- **Datenschutz**: required to submit. Always check it.
- **Result URL pattern**:
  `https://www.termino.gv.at/meet/de/p/{token}-{node_id}?authkey={authkey}`
  - Drop `?authkey=…` → share URL for participants
  - Drop `/de` → language-neutral share URL (recommended)
  - Replace `p/{token}-{node_id}` with `node/{node_id}/edit` → edit URL
  - `…/node/{node_id}/export/csv` → CSV export

## Config schema

```json
{
  "title":       "Pirate Crew — Treasure-Map Workshop",
  "location":    "Captain's Quarters (Online via Discord)",
  "inviter":     "Captain Blackbeard",
  "email":       "captain@example.org",
  "description": "Ahoy mateys! Bring yer quills and at least one rumor of buried gold.",
  "yesnomaybe":   true,
  "allowcomment": true,
  "require_email": false,
  "notify_on_answers": true,
  "screenshot_dir": "/tmp",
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

## Dependencies

- `playwright` (Python) with chromium installed
  (`pip install playwright && playwright install chromium`)

## Failure modes

- **Form selectors changed**: termino.gv.at uses standard Drupal markup,
  but a redesign would break the script. Symptoms: timeout on `#edit-title`
  or `#edit-submit`. Recon with a fresh DOM dump before patching.
- **Submit gives a validation error**: most often a missing required field
  (title / location / inviter / email / Datenschutz) or an unparseable
  date. The script keeps the page open via `page.screenshot` so the error
  banner is visible.
- **Captcha / honeypot**: termino uses a hidden `your_name` honeypot field
  — leave it blank (the script doesn't touch it).
