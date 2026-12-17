"""Hosted example checks: no console errors, every page renders, suggestion flow, stale-result guard,
keyboard focus kept and visible, aria-live, badge contrast, no sideways scroll at 390 px, pages open at the top,
and text at least 11 px as rendered (including SVG charts), in both color schemes.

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

# Rendered size: CSS font size times any SVG viewBox scaling, so a shrunken chart counts.
TINY = """() => [...document.querySelectorAll('body *')].filter(e => {
    if (!e.childNodes.length || ![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) return false;
    const r = e.getBoundingClientRect();
    if (!r.width || !r.height) return false;
    let size = parseFloat(getComputedStyle(e).fontSize);
    const svg = e.closest('svg');
    if (svg && svg.viewBox.baseVal && svg.viewBox.baseVal.width) {
      size *= svg.getBoundingClientRect().width / svg.viewBox.baseVal.width;
    }
    return size < 10.95;
  }).map(e => e.tagName + ':' + e.textContent.trim().slice(0, 20))"""

# WCAG contrast of an element's text against the nearest opaque background behind it.
CONTRAST = """(sel) => {
  const el = document.querySelector(sel); if (!el) return 0;
  const rgb = c => {  // rgb()/rgba(), or color(srgb r g b / a) with 0-1 channels (what color-mix() computes to)
    const v = (c.match(/[0-9.]+/g) || []).map(Number);
    return c.startsWith('color(') ? v.map((x, i) => i < 3 ? x * 255 : x) : v;
  };
  const lum = c => c.slice(0, 3).map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; })
                    .reduce((a, v, i) => a + v * [0.2126, 0.7152, 0.0722][i], 0);
  let n = el, bg = [255, 255, 255];
  while (n && n.nodeType === 1) {
    const c = rgb(getComputedStyle(n).backgroundColor);
    if (c.length === 3 || (c.length === 4 && c[3] > 0.99)) { bg = c; break; }
    n = n.parentElement;
  }
  const a = lum(rgb(getComputedStyle(el).color)), b = lum(bg);
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}"""


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        problems.append(msg)


def tiny(pg):
    return pg.evaluate(TINY)


with sync_playwright() as p:
    b = p.chromium.launch()
    for scheme in ("light", "dark"):
        ctx = b.new_context(viewport={"width": 1440, "height": 1000}, color_scheme=scheme)
        pg = ctx.new_page()
        errors = []
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status >= 400 else None)
        pg.goto(f"{URL}/")
        pg.wait_for_timeout(400)
        pg.goto(f"{URL}/try/")
        check(pg.locator("#kpis .kpi").count() == 5, f"[{scheme}] overview KPIs")
        check(pg.url.endswith("#page=overview"), f"[{scheme}] hash is #page=overview, not an element id ({pg.url[-20:]})")
        check(not tiny(pg), f"[{scheme}] no text under 11px as rendered {tiny(pg)[:3]}")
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
        ratio = pg.evaluate(CONTRAST, "#suggestion .badge.warn")
        check(ratio >= 4.5, f"[{scheme}] Sample AI response badge contrast {ratio:.2f}:1")
        pg.fill("#d-note", "Asked the marketing tech lead to delete the record")
        pg.click("#record")
        check("OWNERSHIP_DECISIONS" in pg.inner_text("#recorded"), f"[{scheme}] decision recorded")
        pg.select_option("#pick-asset", "citrix-04.meridianbank.example")
        check("behind the WAF" in pg.inner_text("#suggestion"), f"[{scheme}] unprotected asset shows the WAF action")
        # Keyboard focus on the current page's nav button must show a ring as well as the active bar.
        pg.goto(f"{URL}/try/#page=queue")
        pg.wait_for_timeout(300)
        for _ in range(8):  # Tab until the current page's nav button has focus
            pg.keyboard.press("Tab")
            if pg.evaluate("document.activeElement.classList.contains('active')"):
                break
        shadow = pg.evaluate("getComputedStyle(document.activeElement).boxShadow")
        check(pg.evaluate("document.activeElement.classList.contains('active')") and shadow.count("rgb") >= 2,
              f"[{scheme}] current nav item shows the active bar and a focus ring ({shadow})")
        check(not errors, f"[{scheme}] no console errors or 404s {errors[:3]}")
        ctx.close()
    ctx = b.new_context(viewport={"width": 390, "height": 844})
    for page in ("try/", "try/#page=overview", "try/#overview", "try/#page=queue", "try/#page=detail", ""):
        pg = ctx.new_page()  # a fresh load each time, as a reader opening a shared link would
        pg.goto(f"{URL}/{page}")
        pg.wait_for_load_state("load")
        pg.wait_for_timeout(500)
        w = pg.evaluate("[document.documentElement.scrollWidth, window.innerWidth, window.scrollY]")
        check(w[0] <= w[1], f"[390px] no sideways scroll on /{page} {w[:2]}")
        check(w[2] == 0, f"[390px] /{page} opens at the top with the header visible (scrollY {w[2]})")
        if page.startswith("try/"):
            check(not tiny(pg), f"[390px] no text under 11px as rendered on /{page} {tiny(pg)[:3]}")
            pg.keyboard.press("Tab")
            first = pg.evaluate("document.activeElement.className + ' ' + document.activeElement.tagName")
            pg.keyboard.press("Tab")
            second = pg.evaluate("document.activeElement.className + ' ' + document.activeElement.tagName")
            check("nav" in first or "nav" in second, f"[390px] the first Tabs reach the navigation on /{page} ({first}; {second})")
        pg.close()
    # Every chart label and count must sit fully inside its SVG (text-anchor="end" labels can run off the left).
    for width in (320, 360, 375, 390, 414, 768, 1440):
        cx = b.new_context(viewport={"width": width, "height": 900})
        pg = cx.new_page()
        pg.goto(f"{URL}/try/")
        pg.wait_for_timeout(400)
        clipped = pg.evaluate("""() => [...document.querySelectorAll('.chart svg')].flatMap(svg => {
            const box = svg.getBoundingClientRect();
            return [...svg.querySelectorAll('text')].map(t => [t.textContent, t.getBoundingClientRect()])
              .filter(([, r]) => r.left < box.left - 0.5 || r.right > box.right + 0.5)
              .map(([s, r]) => s + ' by ' + Math.round(Math.max(box.left - r.left, r.right - box.right)) + 'px');
          })""")
        check(not clipped, f"[{width}px] no chart label clipped by the SVG edge {clipped[:3]}")
        cx.close()
    b.close()
print("PROBLEMS:", problems or "none")
