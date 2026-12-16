"""Hosted example checks: no console errors, every page renders, suggestion flow, stale-result guard,
keyboard focus kept, aria-live, no sideways scroll at 390 px, text at least 11 px, both color schemes.

Run from the repo root:  .venv/bin/python scripts/check_try.py   (serves docs/ itself)
"""

import functools
import http.server
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

DOCS = Path(__file__).resolve().parents[1] / "docs"
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(DOCS)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_port}"
problems = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        problems.append(msg)


with sync_playwright() as p:
    b = p.chromium.launch()
    for scheme in ("light", "dark"):
        ctx = b.new_context(viewport={"width": 1440, "height": 1000}, color_scheme=scheme)
        pg = ctx.new_page()
        errors = []
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status >= 400 else None)
        for page in ("try/", "./"):
            pg.goto(f"{URL}/{page}")
            pg.wait_for_timeout(400)
        pg.goto(f"{URL}/try/")
        check(pg.locator("#kpis .kpi").count() == 5, f"[{scheme}] overview KPIs")
        small = pg.evaluate("""() => [...document.querySelectorAll('body *')].filter(e => e.offsetParent && e.childNodes.length &&
            [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) && parseFloat(getComputedStyle(e).fontSize) < 11)
            .map(e => e.tagName + ':' + e.textContent.trim().slice(0, 20))""")
        check(not small, f"[{scheme}] no text under 11px {small[:3]}")
        pg.click("text=Gap queue")
        check(pg.locator("#q-table tbody tr").count() == 50, f"[{scheme}] queue lists 50 gaps")
        pg.fill("#f-search", "promo")
        check(pg.locator("#q-table tbody tr").count() > 0 and "gaps in view" in pg.inner_text("#q-status"),
              f"[{scheme}] search filters and announces")
        pg.fill("#f-search", "")
        pg.locator("#q-table .linkbtn").first.click()
        check(pg.is_visible("#detail") and pg.evaluate("document.activeElement.id") == "pick-asset",
              f"[{scheme}] row opens detail with focus on the asset picker")
        # Start a suggestion, switch assets mid-way: the old result must not appear.
        pg.click("#suggest")
        pg.wait_for_timeout(800)
        pg.select_option("#pick-asset", "summer-promo.meridianbank.example")
        pg.wait_for_timeout(8500)
        check(pg.inner_text("#suggestion").strip() == "", f"[{scheme}] stale suggestion dropped after switching assets")
        pg.focus("#suggest")
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(600)
        check(pg.evaluate("document.activeElement.id") == "suggest" and pg.get_attribute("#suggest", "aria-disabled") == "true",
              f"[{scheme}] focus stays on the busy button (aria-disabled)")
        pg.wait_for_selector("#suggestion .owner", timeout=10000)
        check("Campaign Microsites" in pg.inner_text("#suggestion") and "Sample AI response" in pg.inner_text("#suggestion"),
              f"[{scheme}] sample suggestion labelled and correct")
        pg.fill("#d-note", "Asked the marketing tech lead to delete the record")
        pg.click("#record")
        check("OWNERSHIP_DECISIONS" in pg.inner_text("#recorded"), f"[{scheme}] decision recorded")
        pg.select_option("#pick-asset", "citrix-04.meridianbank.example")
        check("behind the WAF" in pg.inner_text("#suggestion"), f"[{scheme}] unprotected asset shows the WAF action")
        check(not errors, f"[{scheme}] no console errors or 404s {errors[:3]}")
        ctx.close()
    ctx = b.new_context(viewport={"width": 390, "height": 844})
    pg = ctx.new_page()
    for page in ("try/#overview", "try/#queue", "try/#detail", ""):
        pg.goto(f"{URL}/{page}")
        pg.wait_for_timeout(400)
        w = pg.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
        check(w[0] <= w[1], f"[390px] no sideways scroll on /{page} {w}")
    b.close()
print("PROBLEMS:", problems or "none")
