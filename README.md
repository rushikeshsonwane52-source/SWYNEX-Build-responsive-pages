# SWYNEX Task 1: Build responsive pages

Web Development Internship, Task 1. A simulated service booking website built from a supplied practice file.
All data is **synthetic** (fictional practice values). No passwords, personal data or real accounts are used.

## What was built

| Page | File | What it does |
|---|---|---|
| Services | `index.html` | Lists every valid service from the CSV as a card. Filter by start time, sort by ID, price or duration. Records that break a rule are listed in a "need review" box with the reason. |
| Service detail | `service.html?id=SERVICE-0001` | Shows one service and a "Request the slot" button. The request only shows a message on screen; nothing is saved or sent. |
| Data notes | `notes.html` | Explains the fields, the rules and the limits. |

## Original-to-output workflow

```
data/practice-data.csv  (original, unchanged)
        |
        |-- tools/build_fallback.py --> js/data-fallback.js  (embedded copy, used only when opened from file://)
        |
        v
js/csv.js  parse + validate every record (nothing is repaired or defaulted)
        |
        +-- valid records   --> js/app.js --> cards on index.html / detail on service.html
        +-- invalid records --> "need review" list with the reason
```

The original `data/practice-data.csv` and `data/data-dictionary.csv` are copies of the supplied files and were not edited.

## How to run

- **Phone or laptop, simplest:** open `index.html` in a browser. It works straight from the file because of the embedded copy.
- **With a local server (recommended for testing):** `python3 -m http.server 8000` in this folder, then open `http://localhost:8000`.
- **On GitHub Pages:** Settings > Pages > deploy from the `main` branch, root folder.

Re-run the checks (needs Python 3, Node.js and `pip install playwright` with Chromium):

```
python3 tools/build_fallback.py      # only if data/practice-data.csv changes
node tests/parser_tests.js
python3 tests/run_validation.py      # rewrites validation/validation-results.csv and evidence/*.png
```

## Tools

HTML, CSS and plain JavaScript (no framework, no external libraries, no network requests). Python and Playwright (headless Chromium) for the validation run; Node.js for parser unit tests.

## Input fields and units

Fields: `service_id`, `name`, `duration_min`, `price`, `available_slot` (24 records in the supplied file).

| Field | Unit or format | Rule used |
|---|---|---|
| `service_id` | Text, `SERVICE-0000` | Required, matches the pattern, unique |
| `name` | Text | Required. Names repeat (Sample A/B/C), so the ID identifies a service |
| `duration_min` | Minutes | Required, whole number 1 to 480 |
| `price` | Number as supplied | Required, 0 or more |
| `available_slot` | HH:MM, 24-hour | Required, 00:00 to 23:59 |

## Assumptions and decisions

1. **Maximum duration 480 minutes.** The data dictionary gives no limit; 8 hours was chosen as a documented constraint so a violation case can be tested. The supplied data's longest service is 85 minutes.
2. **Currency not shown.** The data dictionary does not name one, so prices appear as plain numbers.
3. **Bad records are never repaired.** Missing or invalid values are not replaced with defaults (task rule: do not silently replace missing values). The record is left out of the service list and reported with the reason.
4. **Duplicate IDs:** the first record keeps the ID, later ones are flagged.
5. **Booking is simulated.** The request button shows a message only.
6. **Accessibility choices:** semantic landmarks, skip link, one `h1` per page, labelled controls, 44 px touch targets, visible keyboard focus, text contrast at least 4.5:1, reduced-motion respected, results count announced with `role="status"`.
7. **Test hook:** `?data=tests/fixtures/<name>.csv` loads a synthetic fixture instead of the real file. Only that folder is allowed.

## Validation

Full table with expected and observed text: `validation/validation-results.csv` (the template `validation-template.csv` filled in from a real run). Observed values were produced by the test run, not typed by hand.

| ID | Case | Result | Evidence |
|---|---|---|---|
| T01 | Normal input: supplied practice-data.csv | PASS | `evidence/T01-normal-mobile.png` |
| T02 | Empty input: header row only, no records | PASS | `evidence/T02-empty-file.png` |
| T02b | Missing input: zero-byte file | PASS | `evidence/T02b-zero-byte-file.png` |
| T02c | Missing values in a record (empty price, empty name) | PASS | `evidence/T02c-missing-values.png` |
| T03 | Constraint violations: negative duration, time 25:61, bad ID, duplicate ID, duration 900, text price | PASS | `evidence/T03-constraint-violations.png` |
| T04 | Filter by start time 11:00 | PASS | `evidence/T04-filter-1100.png` |
| T05 | Sort by price, low to high | PASS | `no screenshot (DOM check)` |
| T06 | Detail page for SERVICE-0001 and slot request | PASS | `evidence/T06-detail-request.png` |
| T07 | Unknown service ID in link | PASS | `evidence/T07-unknown-id.png` |
| T08 | Responsive layout at 320, 375, 768, 1280 px (3 pages each) | PASS | `evidence/T08-responsive-320.png` |
| T09 | Accessibility: structure, labels, keyboard use, focus ring, colour contrast (WCAG AA 4.5:1) | PASS | `evidence/T09-keyboard-focus.png` |
| T10 | Page opened directly from a file (no web server) | PASS | `evidence/T10-file-protocol.png` |
| T11 | Parser edge cases (9 unit tests: quotes, CRLF, BOM, trim, boundaries) | PASS | `tests/parser_tests.js (run: node tests/parser_tests.js)` |

The three required cases are T01 (normal), T02 (empty or missing input, plus T02b and T02c) and T03 (constraint violations).

## Limitations

- Tested in headless Chromium and by viewing screenshots; not tested on every real phone or in Safari or Firefox.
- Accessibility was checked with scripted checks and keyboard use, not with a screen reader.
- No real booking: no accounts, payments, availability conflicts or storage.
- Only the first CSV in `data/` is read; very large files were not tested.
