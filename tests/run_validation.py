"""Runs the browser validation cases and writes validation/validation-results.csv
plus screenshots in evidence/.  Usage:  python3 tests/run_validation.py
Needs: python3, playwright (chromium), node.  Expected values are computed
independently from data/practice-data.csv with Python's csv module."""
import csv, json, subprocess, threading, functools, http.server, socketserver, pathlib, re
from collections import Counter
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
EV = ROOT / "evidence"; EV.mkdir(exist_ok=True)
PORT = 8765
BASE = f"http://127.0.0.1:{PORT}/"

rows = list(csv.DictReader(open(ROOT / "data/practice-data.csv", newline="", encoding="utf-8")))
slot_counts = Counter(r["available_slot"] for r in rows)
cheapest = min(rows, key=lambda r: (float(r["price"]), r["service_id"]))
results = []

def record(tid, case, expected, observed, ok, evidence):
    results.append([tid, case, expected, observed, "PASS" if ok else "FAIL", evidence])
    print(("PASS " if ok else "FAIL ") + tid, case)

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
handler = functools.partial(Quiet, directory=str(ROOT))
socketserver.TCPServer.allow_reuse_address = True
srv = socketserver.TCPServer(("127.0.0.1", PORT), handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()

def lum(h):
    h = h.lstrip("#"); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
def ratio(a, b):
    la, lb = sorted([lum(a), lum(b)], reverse=True); return (la + 0.05) / (lb + 0.05)

def cards(page): return page.locator("#service-list > li").count()
def review_items(page): return page.locator("#review-list > li").all_inner_texts() if page.locator("#review").is_visible() else []

with sync_playwright() as pw:
    br = pw.chromium.launch()
    def new(width=375, height=812):
        ctx = br.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        return ctx, pg, errs

    # ---- T01 normal input
    ctx, pg, errs = new(); pg.goto(BASE + "index.html"); pg.wait_for_selector("#service-list > li")
    n = cards(pg); txt = pg.locator("#result-count").inner_text(); rv = pg.locator("#review").is_visible()
    pg.screenshot(path=str(EV / "T01-normal-mobile.png"), full_page=True)
    ctx.close(); ctx, pg, _ = new(1280, 900); pg.goto(BASE + "index.html"); pg.wait_for_selector("#service-list > li")
    pg.screenshot(path=str(EV / "T01-normal-desktop.png"), full_page=True); ctx.close()
    exp = f"{len(rows)} cards; text 'Showing {len(rows)} of {len(rows)} services.'; review box hidden; no console errors"
    obs = f"{n} cards; text '{txt}'; review box {'visible' if rv else 'hidden'}; console errors: {len(errs)}"
    record("T01", "Normal input: supplied practice-data.csv", exp, obs,
           n == len(rows) and txt == f"Showing {len(rows)} of {len(rows)} services." and not rv and not errs,
           "evidence/T01-normal-mobile.png, evidence/T01-normal-desktop.png")

    # ---- T02 empty / missing input
    ctx, pg, _ = new(); pg.goto(BASE + "index.html?data=tests/fixtures/empty.csv"); pg.wait_for_selector("#result-count.notice")
    n = cards(pg); txt = pg.locator("#result-count").inner_text()
    pg.screenshot(path=str(EV / "T02-empty-file.png"), full_page=True); ctx.close()
    record("T02", "Empty input: header row only, no records",
           "0 cards; message 'No services found in the data file.'", f"{n} cards; message '{txt}'",
           n == 0 and txt == "No services found in the data file.", "evidence/T02-empty-file.png")

    ctx, pg, _ = new(); pg.goto(BASE + "index.html?data=tests/fixtures/zero-byte.csv"); pg.wait_for_selector("main .notice-error")
    msg = pg.locator("main .notice-error").inner_text(); n = cards(pg)
    pg.screenshot(path=str(EV / "T02b-zero-byte-file.png"), full_page=True); ctx.close()
    e = "Services cannot be shown. The data file is empty (no header row found)."
    record("T02b", "Missing input: zero-byte file", f"0 cards; error '{e}'", f"{n} cards; error '{msg}'",
           n == 0 and msg == e, "evidence/T02b-zero-byte-file.png")

    ctx, pg, _ = new(); pg.goto(BASE + "index.html?data=tests/fixtures/missing-values.csv"); pg.wait_for_selector("#service-list > li")
    n = cards(pg); items = review_items(pg); ids = pg.locator("#service-list h2").all_inner_texts()
    pg.screenshot(path=str(EV / "T02c-missing-values.png"), full_page=True); ctx.close()
    ok = n == 1 and len(items) == 2 and any("SERVICE-0102" in i and "Price is missing." in i for i in items) \
         and any("Record 3" in i and "Name is missing." in i for i in items)
    record("T02c", "Missing values in a record (empty price, empty name)",
           "1 card (the complete record); 2 review items ('Price is missing.' for SERVICE-0102, 'Name is missing.' for record 3); no value replaced by a default",
           f"{n} card(s) {ids}; review items: {items}", ok, "evidence/T02c-missing-values.png")

    # ---- T03 constraint violations
    ctx, pg, _ = new(); pg.goto(BASE + "index.html?data=tests/fixtures/violations.csv"); pg.wait_for_selector("#review-list > li")
    n = cards(pg); items = review_items(pg); title = pg.locator("#review-title").inner_text()
    pg.screenshot(path=str(EV / "T03-constraint-violations.png"), full_page=True); ctx.close()
    needs = ["Duration must be a whole number from 1 to 480", "Start time must be HH:MM", "does not match the pattern",
             "is already used by record 1", "(found \"900\")", "Price must be a number"]
    ok = n == 1 and len(items) == 6 and all(any(s in i for i in items) for s in needs) and title == "6 records need review"
    record("T03", "Constraint violations: negative duration, time 25:61, bad ID, duplicate ID, duration 900, text price",
           "1 card; heading '6 records need review'; one reason per bad record, none shown as a service",
           f"{n} card(s); heading '{title}'; {len(items)} review items", ok, "evidence/T03-constraint-violations.png")

    # ---- T04 filter
    ctx, pg, _ = new(); pg.goto(BASE + "index.html"); pg.wait_for_selector("#service-list > li")
    pg.get_by_label("11:00 (").check() if False else pg.locator("#slot-1100").check(force=True)
    n = cards(pg); txt = pg.locator("#result-count").inner_text()
    slots_shown = set(pg.locator("#service-list .slot").all_inner_texts())
    pg.screenshot(path=str(EV / "T04-filter-1100.png"), full_page=True); ctx.close()
    e = slot_counts["11:00"]
    record("T04", "Filter by start time 11:00", f"{e} cards, all with start time 11:00; text 'Showing {e} of {len(rows)} services starting at 11:00.'",
           f"{n} cards; start times shown {sorted(slots_shown)}; text '{txt}'",
           n == e and slots_shown == {"11:00"} and txt == f"Showing {e} of {len(rows)} services starting at 11:00.", "evidence/T04-filter-1100.png")

    # ---- T05 sort
    ctx, pg, _ = new(); pg.goto(BASE + "index.html"); pg.wait_for_selector("#service-list > li")
    pg.select_option("#sort", "price-asc")
    first = pg.locator("#service-list li").first.locator(".sid").inner_text()
    prices = [float(x) for x in pg.locator("#service-list li dl div:nth-child(3) dd").all_inner_texts()]
    ctx.close()
    record("T05", "Sort by price, low to high", f"first card {cheapest['service_id']} (price {cheapest['price']}); prices ascending",
           f"first card {first}; ascending: {prices == sorted(prices)}", first == cheapest["service_id"] and prices == sorted(prices), "no screenshot (DOM check)")

    # ---- T06 detail page + request
    ctx, pg, _ = new(); pg.goto(BASE + "service.html?id=SERVICE-0001"); pg.wait_for_selector("#detail h1")
    h1 = pg.locator("h1").inner_text(); dd = pg.locator(".detail-list dd").all_inner_texts()
    pg.get_by_role("button", name="Request the 11:00 slot").click()
    status = pg.locator("#request-status").inner_text()
    pg.screenshot(path=str(EV / "T06-detail-request.png"), full_page=True); ctx.close()
    ok = h1 == "Sample A" and dd == ["11:00", "84 min", "306"] and "Nothing was saved or sent." in status
    record("T06", "Detail page for SERVICE-0001 and slot request", "h1 'Sample A'; 11:00 / 84 min / 306; status says nothing was saved or sent",
           f"h1 '{h1}'; {dd}; status '{status}'", ok, "evidence/T06-detail-request.png")

    # ---- T07 unknown id
    ctx, pg, _ = new(); pg.goto(BASE + "service.html?id=SERVICE-9999"); pg.wait_for_selector("#detail .notice-error")
    msg = pg.locator("#detail .notice-error").inner_text(); back = pg.get_by_role("link", name="Back to all services").count()
    pg.screenshot(path=str(EV / "T07-unknown-id.png"), full_page=True); ctx.close()
    record("T07", "Unknown service ID in link", "error 'No valid service with ID \"SERVICE-9999\" exists in the data.' and a back link",
           f"error '{msg}'; back link count {back}", msg == 'No valid service with ID "SERVICE-9999" exists in the data.' and back == 1, "evidence/T07-unknown-id.png")

    # ---- T08 responsive
    obs, ok = [], True
    for w, cols in [(320, 1), (375, 1), (768, 2), (1280, 3)]:
        ctx, pg, _ = new(w, 800)
        for name in ["index.html", "service.html?id=SERVICE-0001", "notes.html"]:
            pg.goto(BASE + name); pg.wait_for_load_state("networkidle")
            sw, cw = pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
            if sw > cw: ok = False; obs.append(f"{name}@{w}: overflow {sw}>{cw}")
        pg.goto(BASE + "index.html"); pg.wait_for_selector("#service-list > li")
        got = pg.evaluate("getComputedStyle(document.getElementById('service-list')).gridTemplateColumns.split(' ').length")
        obs.append(f"{w}px: {got} column(s)")
        if got != cols: ok = False
        if w in (320, 768): pg.screenshot(path=str(EV / f"T08-responsive-{w}.png"), full_page=True)
        ctx.close()
    record("T08", "Responsive layout at 320, 375, 768, 1280 px (3 pages each)", "no sideways scrolling; 1, 1, 2, 3 grid columns",
           "; ".join(obs), ok, "evidence/T08-responsive-320.png, evidence/T08-responsive-768.png")

    # ---- T09 accessibility
    ctx, pg, _ = new(1280, 900); notes = []; ok = True
    for name in ["index.html", "service.html?id=SERVICE-0001", "notes.html"]:
        pg.goto(BASE + name); pg.wait_for_load_state("networkidle")
        info = pg.evaluate("""() => ({lang: document.documentElement.lang, h1: document.querySelectorAll('h1').length,
          lm: ['header','nav','main','footer'].every(t => document.querySelector(t)),
          viewport: !!document.querySelector('meta[name=viewport]'), title: document.title.length > 0,
          unnamed: [...document.querySelectorAll('input,select,button,a')].filter(e => !(e.labels && e.labels.length) && !(e.getAttribute('aria-label')) && !e.textContent.trim()).length,
          imgNoAlt: [...document.querySelectorAll('img')].filter(i => !i.hasAttribute('alt')).length})""")
        good = info["lang"] == "en" and info["h1"] == 1 and info["lm"] and info["viewport"] and info["title"] and info["unnamed"] == 0 and info["imgNoAlt"] == 0
        ok &= good; notes.append(f"{name.split('?')[0]}: lang={info['lang']}, h1={info['h1']}, landmarks={info['lm']}, unnamed controls={info['unnamed']}")
    pg.goto(BASE + "index.html"); pg.wait_for_selector("#slot-all")
    pg.keyboard.press("Tab"); first_is_skip = pg.evaluate("document.activeElement.classList.contains('skip')")
    for _ in range(8):
        if pg.evaluate("document.activeElement.id") == "slot-all": break
        pg.keyboard.press("Tab")
    on_chip = pg.evaluate("document.activeElement.id") == "slot-all"
    ring = pg.evaluate("(() => { const s = getComputedStyle(document.activeElement.nextElementSibling); return s.outlineStyle + ' ' + s.outlineWidth })()")
    pg.keyboard.press("ArrowRight"); k = cards(pg)
    pg.screenshot(path=str(EV / "T09-keyboard-focus.png"))
    ok &= first_is_skip and on_chip and ring.startswith("solid") and k == slot_counts["09:00"]
    notes.append(f"keyboard: first Tab stop is skip link={first_is_skip}; Tab reaches time filter={on_chip}; focus outline='{ring}'; ArrowRight -> {k} cards at 09:00 (expected {slot_counts['09:00']})")
    ctx.close()
    pairs = {"ink on bg": ("#172b36", "#eef3f5"), "muted on bg": ("#455a66", "#eef3f5"), "muted on white": ("#455a66", "#ffffff"),
             "white on accent": ("#ffffff", "#0b6e6e"), "accent-dark on white": ("#084f4f", "#ffffff"),
             "ink on slot": ("#172b36", "#f2c14e"), "error on error-bg": ("#8a1c1c", "#fdecec"), "ok on ok-bg": ("#0c4b3a", "#e3f4ee"), "white on ink": ("#ffffff", "#172b36")}
    cr = {k_: round(ratio(*v), 1) for k_, v in pairs.items()}
    ok &= all(v >= 4.5 for v in cr.values()); notes.append("contrast ratios: " + ", ".join(f"{a} {b}:1" for a, b in cr.items()))
    record("T09", "Accessibility: structure, labels, keyboard use, focus ring, colour contrast (WCAG AA 4.5:1)",
           "one h1, lang=en, landmarks, all controls named; skip link first; keyboard filter works; visible focus outline; every text/background pair >= 4.5:1",
           " | ".join(notes), ok, "evidence/T09-keyboard-focus.png")

    # ---- T10 file:// fallback (phone file manager case)
    ctx, pg, _ = new(); pg.goto((ROOT / "index.html").as_uri()); pg.wait_for_selector("#service-list > li")
    n = cards(pg); src = pg.locator("#data-source").inner_text()
    pg.screenshot(path=str(EV / "T10-file-protocol.png")); ctx.close()
    record("T10", "Page opened directly from a file (no web server)", f"{len(rows)} cards; data source says 'embedded copy'",
           f"{n} cards; '{src}'", n == len(rows) and "embedded copy" in src, "evidence/T10-file-protocol.png")
    br.close()
srv.shutdown()

# ---- T11 parser unit tests (node)
pt = json.loads(subprocess.check_output(["node", str(ROOT / "tests/parser_tests.js")], cwd=ROOT))
record("T11", f"Parser edge cases ({len(pt)} unit tests: quotes, CRLF, BOM, trim, boundaries)", f"{len(pt)} of {len(pt)} pass",
       f"{sum(c['pass'] for c in pt)} of {len(pt)} pass", all(c["pass"] for c in pt), "tests/parser_tests.js (run: node tests/parser_tests.js)")

out = ROOT / "validation/validation-results.csv"
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["test_id", "test_case", "expected", "observed", "pass_fail", "evidence"]); w.writerows(results)
print(f"\n{sum(r[4]=='PASS' for r in results)} of {len(results)} passed -> {out.relative_to(ROOT)}")
