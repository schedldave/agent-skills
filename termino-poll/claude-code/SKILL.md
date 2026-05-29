---
name: termino-poll
description: Create an Austrian termino.gv.at Terminumfrage (meeting poll, Doodle-like) by driving the browser end-to-end via Claude's Chrome MCP tools. Use when the user wants a poll/Terminabstimmung at termino.gv.at, asks for a "Doodle but Austrian", references a termino.gv.at/meet/ URL, or pastes a list of dates + slot ranges to coordinate across people. Returns share + admin URLs. No login required (only booking lists need an account).
---

# termino-poll — create a Terminumfrage from the browser

This is the Claude Code / Cowork variant of the [openclaw `termino-poll`
skill](../openclaw/SKILL.md). It does the same job, but instead of a
Playwright script it drives the live page through the
`mcp__Claude_in_Chrome__*` tools — useful when you don't want to install a
separate Python runtime, or when the user wants to watch the form fill in
real time.

The target form is the Drupal-based poll creator at
`https://www.termino.gv.at/meet/en/node/add/meetingpoll`. Polls (not booking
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
3. **Inviter name** (Wer lädt ein) — defaults to "Gast"; ask for the user's real name
4. **Email** (admin link goes here — only the inviter sees it)
5. **Slots** — a list of dates with 1 h (or arbitrary) time-string slots per date
6. **Description** (Beschreibung) — invitation text; often the user has it pre-written

Optional defaults (apply unless user opts out):
- `yesnomaybe=true` — show the "Vielleicht" option (under collapsed "Settings")
- `allowcomment=true` — allow public comments
- `require_email=false` — don't force voters to enter email
- Datenschutz is mandatory and gets checked automatically

If the user just gives "1 h slots between 12 and 15", expand to
`["12:00 - 13:00", "13:00 - 14:00", "14:00 - 15:00"]`. The form internally
stores each slot as `HH:MM->HH:MM` (ASCII arrow); when echoing back to the
user, format as `12:00–13:00`.

## Workflow

Always confirm with the user **before** clicking the final Save. A submitted
poll is publicly visible at its share URL and triggers an email to the
inviter.

### 1. Open the form

Navigate to `https://www.termino.gv.at/meet/` and click "CREATE MEETING
POLL". You land on `/meet/en/node/add/meetingpoll`.

### 2. Fill the header fields

Use `form_input` against refs from `read_page`:

- Title textbox
- Location textbox (placeholder: "Address, room number, virtual")
- "Who is inviting" textbox (replace the default "Gast")
- "Your email address" textbox
- Description textarea ("Invitation text, agenda,...")

Leave "Notify on answers" checked.

### 3. Add date rows ("More choices")

The form starts with **3 date rows**. Each click on the "More choices" button
(title="If the amount of rows above isn't enough, click here to add more
choices.") adds one more row via AJAX.

**Gotcha — AJAX needs ~3–4 s per click.** Fast successive clicks get dropped
silently. Pattern inside a `browser_batch`:

```
[click ref, wait 4s, click ref, wait 4s, …]
```

The button's ref stays valid across re-renders. Sanity-check between bursts:

```js
document.querySelectorAll('input[value="Remove this day"]').length
```

Target: total rows = number of distinct dates.

### 4. Add suggestion columns ("More suggestions")

Each row starts with **1 time-slot column**. The "More suggestions" button
adds one column to every row. Same 4-second wait pattern.

Target: total columns = the **maximum** number of slots any single date
needs. Shorter days get empty cells.

Verify:

```js
document.querySelectorAll('input[placeholder="z.B. HH:MM"]').length
// should equal rows * columns
```

### 5. Fill dates and times via JavaScript

Per-field clicks are slow and brittle. Set everything in one
`javascript_tool` call. Each row has three `<select>` elements (day, month,
year) and N time `<input>` fields. The HTML5 pattern accepts
`HH:MM` *or* `HH:MM->HH:MM`; use the range form so users see the duration.

```js
const dates = [
  {day: 11, month: 6, year: 2026, times: ['12:00->13:00', '13:00->14:00']},
  // ...
];
const rows = document.querySelectorAll('table tbody tr');
const setSelect = (el, v) => { el.value = String(v); el.dispatchEvent(new Event('change', {bubbles: true})); };
const setInput = (el, v) => { el.value = v; el.dispatchEvent(new Event('input', {bubbles: true})); el.dispatchEvent(new Event('change', {bubbles: true})); };
for (let i = 0; i < dates.length; i++) {
  const row = rows[i];
  const selects = row.querySelectorAll('select');
  const inputs = row.querySelectorAll('input[placeholder="z.B. HH:MM"]');
  setSelect(selects[0], dates[i].day);
  setSelect(selects[1], dates[i].month);
  setSelect(selects[2], dates[i].year);
  for (let j = 0; j < inputs.length; j++) setInput(inputs[j], dates[i].times[j] || '');
}
```

The form ignores the original epoch-timestamp keys baked into the input
names — the actual submitted date comes from the dropdown values, so it's
safe to repurpose row 0's "May 30" slot into "June 11".

### 6. **Gotcha — clear the empty mask values**

The time-input plugin paints empty cells with the literal string
`__:__->__:__`. Visually it looks like a placeholder, but it's a real
`<input value="__:__->__:__">`. The server rejects every such cell with
*"Problem with '__:__->__:__': This is no appropriate time value."* and
sends you back to the form.

Immediately before submitting, scrub every empty-or-masked input:

```js
document.querySelectorAll('input[placeholder="z.B. HH:MM"]').forEach(el => {
  if (el.value.includes('_')) el.value = '';
});
```

Belt-and-braces: register a `formdata` listener too. The mask plugin
sometimes re-paints empties between your clear and the form serialisation:

```js
document.querySelector('form').addEventListener('formdata', (e) => {
  for (const [k, v] of Array.from(e.formData.entries())) {
    if (typeof v === 'string' && v.includes('__')) e.formData.set(k, '');
  }
}, true);
```

### 7. Optional settings (under "SETTINGS" disclosure)

If the user wants `yesnomaybe`, `allowcomment`, or `require_email`, open the
settings panel and toggle the matching checkboxes. The default ticks
(`yesnomaybe=true`, `allowcomment=true`) are common enough that you can ask
once at intake.

### 8. Check Privacy and Save

Tick the **Privacy** checkbox (required). Then **ask the user for explicit
permission before clicking Save** — this publishes a public URL and sends
mail. Both accepting the terms and clicking Save are confirmation-required
actions.

### 9. **Gotcha — never `form.submit()`, always click the button**

The site has an antibot guard. `form.submit()` and `form.requestSubmit()`
bounce you to `/meet/antibot` with *"You have reached this page because you
submitted a form that required JavaScript to be enabled."* Only a real
click on the rendered Save button passes.

Use `find` to get the current ref for the Save button, then:

```
scroll_to ref → wait 2s → left_click ref → wait 8s
```

Coordinate-based clicks (`computer left_click [x, y]`) are unreliable: the
layout shifts after each AJAX update and you'll hit a neighbouring "X
(Remove this day)" button instead. Always go through the ref.

### 10. Capture the links

On success the URL changes to
`/meet/en/p/<token>-<node_id>?authkey=<key>` and a green "Meeting poll has
been created" banner appears. TERMINO also emails the same links to the
inviter. Two links to extract from the page:

- **Share URL** (give to participants) — the URL **without** `?authkey=…`
- **Admin URL** (keep private) — the URL **with** `?authkey=…`

Also useful (derive by URL-pattern, not by clicking links):

- **Edit URL**: `…/node/<node_id>/edit`
- **CSV export**: `…/node/<node_id>/export/csv`

Present share + admin clearly labelled, and warn the user not to forward the
admin one.

## Failure recovery

- **Red error banner, still on `/node/add/meetingpoll`**: data is preserved
  server-side. Re-run the clear-masks step and click Save again — no need to
  re-enter anything.
- **Landed on `/meet/antibot`**: you used a JS submit. Navigate `back` (form
  data is preserved) and submit via a real button click instead.
- **More-choices / more-suggestions click had no effect**: AJAX was still
  in flight. Wait another 3 s and re-check the DOM count before clicking
  again.

## Why this skill exists

The form looks unremarkable but stacks three traps — AJAX timing, an
input-mask that fills "empty" with garbage, and an antibot guard that
rejects programmatic submits. Each one is invisible until it breaks the
submit. Baking the working sequence into a skill saves the next run from
rediscovering them in the wrong order.

For the Playwright/script variant of the same workflow (faster, headless,
config-file driven), use [`../openclaw/`](../openclaw/SKILL.md).
