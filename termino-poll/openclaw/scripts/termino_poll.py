#!/usr/bin/env python3
"""Create a Termino.gv.at Terminumfrage (meeting poll) via Playwright.

Reads a JSON config (path passed as positional arg) and either dry-runs
(default — fills the form, screenshots, exits) or submits (--submit) the poll.

Config JSON schema (all strings unless noted):

    {
        "title":       "...",                # required
        "location":    "...",                # required
        "inviter":     "...",                # required — "Wer lädt ein"
        "email":       "...",                # required — admin link goes here
        "description": "...",                # required (can be empty string)
        "days": [                            # required, one entry per date
            {"day": 11, "month": 6, "year": 2026,
             "slots": ["12:00 - 13:00", "13:00 - 14:00"]}
        ],
        "yesnomaybe":   true,                # optional, default true
        "allowcomment": true,                # optional, default true
        "require_email": false,              # optional, default false
        "notify_on_answers": true,           # optional, default true (site
                                             #   pre-checks it) — false stops
                                             #   one mail per answer
        "screenshot_dir": "/tmp"             # optional, default /tmp
    }

Output (stdout): JSON dict with keys
    share_url, admin_url, edit_url, csv_url, node_id, result_url
"""
import argparse
import asyncio
import json
import re
import sys
from pathlib import Path

from playwright.async_api import async_playwright

FORM_URL = "https://www.termino.gv.at/meet/de/node/add/meetingpoll"


# --- helpers ----------------------------------------------------------------


async def n_rows(page) -> int:
    return await page.locator("select[name$='[chdate][year]']").count()


async def n_cols_row1(page) -> int:
    return await page.evaluate(
        """() => {
            const sel = document.querySelector("select[name*='chdate']");
            if (!sel) return 0;
            return sel.closest('tr')
                      .querySelectorAll("input[name*='chsuggestions']").length;
        }"""
    )


async def wait_for_count(getter, target_pred, *, timeout_ms=6000, step_ms=150):
    """Poll an async getter until target_pred(value) is True, or timeout."""
    elapsed = 0
    while elapsed < timeout_ms:
        if target_pred(await getter()):
            return True
        await asyncio.sleep(step_ms / 1000)
        elapsed += step_ms
    return False


async def click_until_grow(page, button_locator, getter, *, max_clicks=40):
    """Click `button_locator` until `getter()` strictly increases each time,
    stopping when getter returns target_value via outer caller."""
    raise NotImplementedError  # see grow_to below


async def grow_to(page, target_rows: int, target_cols: int) -> None:
    """Grow the slots table to at least target_rows × target_cols.

    Drupal's AJAX doesn't always settle within networkidle, so we poll the
    DOM until the count increases before issuing the next click.
    """
    safety = 0
    while await n_rows(page) < target_rows and safety < 40:
        before = await n_rows(page)
        await page.locator("input[name='op'][value='Tag hinzufügen']").click()
        await wait_for_count(lambda: n_rows(page), lambda v: v > before)
        safety += 1
    safety = 0
    while await n_cols_row1(page) < target_cols and safety < 40:
        before = await n_cols_row1(page)
        # The "Zeitspalte hinzufügen" button has two copies (above + below the
        # table); the second/last one is always present and stable.
        await page.locator("input[name='op'][value='Zeitspalte hinzufügen']").last.click()
        await wait_for_count(lambda: n_cols_row1(page), lambda v: v > before)
        safety += 1


async def trim_to(page, target_rows: int) -> None:
    """Remove excess rows by clicking 'Diesen Tag entfernen' on the last row."""
    safety = 0
    while await n_rows(page) > target_rows and safety < 20:
        before = await n_rows(page)
        await page.locator("input[value='Diesen Tag entfernen']").last.click()
        await wait_for_count(lambda: n_rows(page), lambda v: v < before)
        safety += 1


async def row_keys(page) -> list[str]:
    """Read the bracket-key (timestamp or 'new:N') of each visible row."""
    return await page.locator("select[name$='[chdate][year]']").evaluate_all(
        """els => els.map(e => {
              const m = e.name.match(/\\[choices\\]\\[([^\\]]+)\\]\\[chdate\\]/);
              return m ? m[1] : null;
        })"""
    )


# --- main flow --------------------------------------------------------------


async def run(cfg: dict, *, submit: bool, screenshot_dir: Path) -> dict:
    days = cfg["days"]
    target_rows = len(days)
    target_cols = max((len(d["slots"]) for d in days), default=1)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context(locale="de-AT")
        page = await ctx.new_page()
        await page.goto(FORM_URL, wait_until="networkidle")

        # --- basics ---
        await page.fill("#edit-title", cfg["title"])
        await page.fill("#edit-field-mme-location-und-0-value", cfg["location"])
        await page.fill("#edit-field-mme-username-und-0-value", cfg["inviter"])
        await page.fill("#edit-field-mme-email-und-0-email", cfg["email"])
        await page.fill("#edit-body-und-0-value", cfg.get("description", ""))

        # --- grow slot table ---
        await grow_to(page, target_rows, target_cols)
        # may overshoot by 1 row due to Drupal's auto-blank row — trim it.
        await trim_to(page, target_rows)

        # --- fill dates + times ---
        # Target rows by DOM position (nth-child) rather than by name, because
        # the bracket key in the input name has occasional races with Drupal
        # AJAX that leave row 0's sugg:0 unfilled when changing dates that
        # span multiple months.
        for r, day in enumerate(days):
            d, m, y = int(day["day"]), int(day["month"]), int(day["year"])
            row = page.locator("table#poll-choice-table tbody tr").nth(r)
            await row.locator("select[name$='[chdate][day]']").select_option(value=str(d))
            await row.locator("select[name$='[chdate][month]']").select_option(value=str(m))
            await row.locator("select[name$='[chdate][year]']").select_option(value=str(y))
            for c, slot in enumerate(day["slots"]):
                await row.locator(
                    f"input[name$='[chsuggestions][sugg:{c}]']"
                ).fill(slot)

        # --- options ---
        # "Vielleicht" lives inside the collapsed "Weitere Optionen" section.
        try:
            await page.get_by_role("link", name=re.compile("Weitere Optionen", re.I)).first.click()
        except Exception:
            pass  # may already be expanded or behave differently in future versions
        await page.wait_for_timeout(300)

        opts = [
            ("#edit-field-mme-makemeeting-und-0-yesnomaybe", cfg.get("yesnomaybe", True)),
            ("#edit-field-allowcomment-und",                 cfg.get("allowcomment", True)),
            ("#edit-field-require-email-und",                cfg.get("require_email", False)),
            # Termino pre-checks this one; it mails the inviter on every single
            # answer. Set false for large groups.
            ("#edit-field-notify-on-answers-und",            cfg.get("notify_on_answers", True)),
            ("#edit-field-datenschutz-und",                  True),   # mandatory
        ]
        for sel, want in opts:
            try:
                is_on = await page.is_checked(sel)
                if want and not is_on:
                    await page.check(sel, force=True)
                elif not want and is_on:
                    await page.uncheck(sel, force=True)
            except Exception as e:
                print(f"WARN: option {sel} failed: {e}", file=sys.stderr)

        # --- dry-run: screenshot only ---
        screenshot_dir.mkdir(parents=True, exist_ok=True)
        filled_png = screenshot_dir / "termino_filled.png"
        await page.screenshot(path=str(filled_png), full_page=True)

        result = {
            "filled_screenshot": str(filled_png),
            "share_url": None,
            "admin_url": None,
            "edit_url": None,
            "csv_url": None,
            "node_id": None,
            "result_url": None,
            "result_screenshot": None,
        }

        if not submit:
            await browser.close()
            return result

        # --- submit ---
        await page.locator("#edit-submit").click()
        try:
            await page.wait_for_url(re.compile(r"/meet/de/(?!node/add)"), timeout=30000)
        except Exception:
            pass
        await page.wait_for_load_state("networkidle")

        result_png = screenshot_dir / "termino_result.png"
        await page.screenshot(path=str(result_png), full_page=True)
        result["result_screenshot"] = str(result_png)
        result["result_url"] = page.url

        m = re.match(
            r"(https://www\.termino\.gv\.at/meet/de/p/[a-f0-9]+-(\d+))\?authkey=([a-f0-9]+)",
            page.url,
        )
        if m:
            admin_path, node_id, authkey = m.group(1), m.group(2), m.group(3)
            result["node_id"] = node_id
            result["admin_url"] = f"{admin_path}?authkey={authkey}"
            result["share_url"] = admin_path.replace("/meet/de/p/", "/meet/p/")
            result["edit_url"] = (
                f"https://www.termino.gv.at/meet/de/node/{node_id}/edit?authkey={authkey}"
            )
            result["csv_url"] = (
                f"https://www.termino.gv.at/meet/de/node/{node_id}/export/csv"
            )

        await browser.close()
        return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config", type=Path, help="Path to JSON config")
    ap.add_argument("--submit", action="store_true",
                    help="Actually submit (default: dry-run, screenshot only)")
    args = ap.parse_args()

    cfg = json.loads(args.config.read_text())
    screenshot_dir = Path(cfg.get("screenshot_dir", "/tmp"))

    result = asyncio.run(run(cfg, submit=args.submit, screenshot_dir=screenshot_dir))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
