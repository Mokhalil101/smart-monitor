"""Browser end-to-end test for SMART MONITOR (real Chromium + real Pyodide + real Python engine).

    pip install playwright && playwright install chromium
    python tests/e2e/run_e2e.py                      # downloads Pyodide from the jsDelivr CDN
    python tests/e2e/run_e2e.py --pyodide-dir DIR    # use a local Pyodide 0.26.4 folder instead (offline)
                                                     #   e.g. DIR=node_modules/pyodide after `npm i pyodide@0.26.4`
Exit code 0 only if every check passed.
"""
import argparse, functools, http.server, json, math, mimetypes, os, random, re, socketserver, sys, threading, time

from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CDN = "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/"
RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((bool(cond), name, detail))
    print(("PASS  " if cond else "FAIL  ") + name + (f"   [{detail}]" if detail and not cond else ""))
    return bool(cond)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Quiet, directory=ROOT)
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pyodide-dir")
    ap.add_argument("--headed", action="store_true")
    args = ap.parse_args()
    srv, port = serve()
    base = f"http://127.0.0.1:{port}/index.html"
    errors = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=not args.headed)
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        page = ctx.new_page()
        page.set_default_timeout(60000)
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text and "Failed to load resource" not in m.text else None)
        page.on("pageerror", lambda e: errors.append("PAGEERROR " + str(e)))
        if args.pyodide_dir:
            pdir = os.path.abspath(args.pyodide_dir)

            def cdn(route):
                fn = route.request.url.split("/full/")[1].split("?")[0]
                ctype = "application/wasm" if fn.endswith(".wasm") else (mimetypes.guess_type(fn)[0] or "application/octet-stream")
                route.fulfill(path=os.path.join(pdir, fn), content_type=ctype)
            page.route(CDN + "**", cdn)

        # ------------------------------------------------------------------ helpers
        def goto(h):
            page.evaluate(f"location.hash='{h}'")
            page.wait_for_timeout(150)

        def cards():
            out = {}
            for c in page.query_selector_all("#view .cards .card"):
                out[c.query_selector("small").inner_text().strip()] = c.query_selector("b").inner_text().strip()
            return out

        def upload(name, data, mime="text/csv"):
            if isinstance(data, str):
                data = data.encode("utf-8")
            goto("#data")
            page.set_input_files("#up", files=[{"name": name, "mimeType": mime, "buffer": data}])
            page.wait_for_function("document.querySelector('#drop') && !/Reading/.test(document.querySelector('#drop').innerText)")

        def sample(name):
            with open(os.path.join(ROOT, name), "rb") as fh:
                return fh.read()

        def run_staged():
            page.click("#runbtn")
            page.wait_for_function("location.hash==='#overview' && !document.querySelector('#busy.on')")
            page.wait_for_selector("#view .cards")

        def view_text():
            return page.inner_text("#view")

        def toast_text():
            return " | ".join(t.inner_text() for t in page.query_selector_all("#toasts .toast"))

        # ------------------------------------------------------------------ boot
        t0 = time.time()
        page.goto(base)
        page.wait_for_selector("#view .cards", timeout=180000)
        check("App boots: Pyodide + engine modules load, demo dataset analysed", True)
        c = cards()
        check("Demo dataset shown on Overview (60 obs, 1 missing)", c.get("Observations") == "60" and c.get("Missing") == "1", str(c))
        demo_current = c.get("Current value")
        check("Demo dataset page shows its name", "Original demo dataset" in page.inner_text("#view"))

        # 1. original sample dataset uploaded as a file ---------------------------------------
        upload("server_metrics.csv", sample("data/processed/server_metrics.csv"))
        check("[1] Upload original sample: file name shown", "server_metrics.csv" in page.inner_text("#drop"))
        txt = view_text()
        check("[1] Records (60) and columns (5) detected", "Records detected\n60" in txt and "Columns\n5" in txt, txt[:300])
        check("[1] Preview table shows 20 file rows", len(page.query_selector_all("table.pv tr")) == 21)
        check("[1] Auto-detected time_minutes / cpu_utilization / ground_truth / measurement_status",
              page.input_value("#m_time") == "time_minutes" and page.input_value("#m_val") == "cpu_utilization"
              and page.input_value("#m_truth") == "ground_truth" and page.input_value("#m_status") == "measurement_status")
        check("[1] Validation passes, Run enabled", page.is_enabled("#runbtn") and "READY TO ANALYSE" in view_text())
        run_staged()
        c = cards()
        check("[1] Analysis of uploaded sample: 60 obs, 1 missing, >=1 anomaly", c["Observations"] == "60" and c["Missing"] == "1" and int(c["Anomalies"]) >= 1, str(c))
        check("[1] Uploaded sample reproduces the built-in demo result", c["Current value"] == demo_current)

        # 2. standard schema, different file ----------------------------------------------------
        upload("std.csv", sample("data/samples/standard_with_ground_truth.csv"))
        run_staged()
        c = cards()
        check("[2] Standard-schema CSV: 40 obs, 1 missing", c["Observations"] == "40" and c["Missing"] == "1", str(c))
        check("[2] Overview now shows the new file name", "std.csv" in page.inner_text("#view"))
        goto("#lab")
        check("[2] Lab shows ground-truth validation for uploaded data", "ground-truth check" in view_text().lower())
        for stage in ("A · Measurement confidence", "B · Linear interpolation", "C · Least squares trend", "D · Root finding", "E · Numerical differentiation", "F · Numerical integration", "G · ODE (Euler"):
            check(f"[2] Lab module present: {stage}", stage in view_text())
        check("[2] Both root finders ran (Bisection and Newton rows)", "Bisection" in view_text() and "Newton" in view_text())
        check("[2] All 8 academic validation scenarios pass", view_text().count("PASS") == 8 and "FAIL" not in view_text())

        # 3. different column names -----------------------------------------------------------------
        upload("diff.csv", sample("data/samples/different_column_names.csv"))
        check("[3] 'elapsed_time' detected as time column", page.input_value("#m_time") == "elapsed_time")
        check("[3] 'CPU Usage' detected as measurement", page.input_value("#m_val") == "CPU Usage")
        run_staged()
        c = cards()
        check("[3] Different-column file analysed with its own 48 records", c["Observations"] == "48", str(c))
        raw_first = float(sample("data/samples/different_column_names.csv").decode().splitlines()[1].split(",")[1])
        goto("#data")
        rows = page.query_selector_all("#view .sec:has(h2:text('Records of the active dataset')) table tr")
        check("[3] Dashboard records use the uploaded values (first raw value matches file)", abs(float(rows[1].query_selector_all("td")[1].inner_text()) - raw_first) < 0.006, rows[1].inner_text())
        check("[3] Unit not stated in 'elapsed_time' -> labelled 'units' (user can pick one)", "unit: units" in view_text())

        # manual column override: choose a different measurement column and verify results change -----
        two = "time,alpha,beta\n" + "\n".join(f"{i},{20+i*0.5},{90-i*1.5}" for i in range(30)) + "\n"
        upload("two_numeric.csv", two)
        check("[3b] Ambiguous numeric columns: user is asked to confirm", "please confirm" in view_text().lower())
        run_staged()
        cur_alpha = cards()["Current value"]
        goto("#data")
        page.select_option("#m_val", "beta")
        check("[3b] Mapping change re-validates", "READY TO ANALYSE" in view_text())
        run_staged()
        check("[3b] Choosing another column changes the analysed numbers", cards()["Current value"] != cur_alpha, f"{cur_alpha} vs {cards()['Current value']}")

        # 4. missing measurements -----------------------------------------------------------------------
        upload("missing.csv", sample("data/samples/missing_measurements.csv"))
        check("[4] Validation reports missing and non-numeric values", "Missing measurements" in view_text() and "Non-numeric measurements" in view_text())
        run_staged()
        check("[4] 5 missing measurements counted (3 blank + N/A + text)", cards()["Missing"] == "5", str(cards()))
        goto("#lab")
        check("[4] Lab lists estimated values with interpolation arithmetic", "y = y₀ + (y₁ − y₀)" in view_text() and "interpolation" in view_text())

        # 5. corrupted measurements ------------------------------------------------------------------------
        upload("corrupt.csv", sample("data/samples/corrupted_measurements.csv"))
        run_staged()
        c = cards()
        check("[5] Corrupted spikes detected as anomalies (3)", c["Anomalies"] == "3", str(c))

        # 6. unequal time intervals --------------------------------------------------------------------------
        upload("unequal.csv", sample("data/samples/unequal_spacing.csv"))
        check("[6] Unequal spacing reported as information", "Unequal time intervals" in view_text())
        run_staged()
        goto("#lab")
        check("[6] Simpson reports it needs equal spacing; trapezoid still computed", "equal spacing" in view_text() and "Trapezoid" in view_text())

        # 7. invalid timestamps -----------------------------------------------------------------------------------
        upload("badtime.csv", sample("data/samples/invalid_timestamps.csv"))
        check("[7] Invalid timestamps block the analysis (Run disabled)", not page.is_enabled("#runbtn") and "Invalid timestamps" in view_text())
        page.select_option("#m_bt", "skip")
        check("[7] 'Skip those rows' resolves it", page.is_enabled("#runbtn"))
        run_staged()
        check("[7] 28 of 30 rows analysed after skipping 2 invalid timestamps", cards()["Observations"] == "28", str(cards()))
        upload("badorder.csv", sample("data/samples/invalid_time_order.csv"))
        check("[7b] Out-of-order time blocks analysis", not page.is_enabled("#runbtn") and "not in increasing order" in view_text())
        page.select_option("#m_us", "sort")
        check("[7b] 'Sort by time' resolves it", page.is_enabled("#runbtn"))
        upload("dups.csv", sample("data/samples/duplicate_timestamps.csv"))
        check("[7c] Duplicate timestamps block analysis", not page.is_enabled("#runbtn") and "Duplicate timestamps" in view_text())
        page.select_option("#m_dp", "mean")
        run_staged()
        check("[7c] Averaged duplicates: 26 unique timestamps analysed", cards()["Observations"] == "26", str(cards()))
        goto("#data")
        check("[7c] Original file text unchanged note shown", "file itself is unchanged" in view_text())

        # 8. empty CSV / 9. unsupported / other rejects -----------------------------------------------------------------
        upload("empty.csv", b"")
        check("[8] Empty file rejected with a clear message", "empty" in toast_text().lower())
        upload("blank.csv", b"   \n\n  ")
        check("[8] Whitespace-only file rejected", "empty" in page.inner_text("#drop").lower())
        upload("header_only.csv", "a,b,c\n")
        check("[8] Header-only file rejected", "no data rows" in page.inner_text("#drop"))
        upload("book.xlsx", b"PK\x03\x04binary", "application/vnd.ms-excel")
        check("[9] .xlsx rejected with a hint to export CSV", "not a supported file type" in page.inner_text("#drop") and "Save As" in page.inner_text("#drop"))
        upload("data.json", b'{"a": 1}', "application/json")
        check("[9] .json rejected", "not a supported file type" in page.inner_text("#drop"))
        upload("fake.csv", b"PK\x03\x04\x00\x00abc\x00\x01", "text/csv")
        check("[9] Binary content with a .csv name rejected", "binary" in page.inner_text("#drop"))
        upload("text.csv", "a,b\n" + "\n".join("foo,bar" for _ in range(10)))
        check("[9] No numeric column: clear error, Run disabled", not page.is_enabled("#runbtn") and "No measurement column" in view_text())
        upload("few.csv", "t,v\n1,2\n2,3\n")
        check("[9] Too few records blocked", not page.is_enabled("#runbtn") and "Too few records" in view_text())
        upload("ragged.csv", "a,b\n" + "\n".join('1,"x' for _ in range(8)))
        check("[9] Malformed CSV (bad quoting) gives a message, not a crash", "malformed" in page.inner_text("#drop").lower())
        big = "t,v\n" + "\n".join(f"{i},{i%7}.123456" for i in range(300000))
        upload("big.csv", big)
        check("[9] File over 2 MB rejected before reading", "2 MB" in page.inner_text("#drop"), page.inner_text("#drop")[:200])

        # 10. second dataset after analysing the first; stale results never shown ----------------------------------------
        upload("first.csv", "time_minutes,cpu_utilization\n" + "\n".join(f"{i},{30+i}" for i in range(20)))
        run_staged()
        first = cards()
        upload("second.csv", "time_minutes,cpu_utilization\n" + "\n".join(f"{i},{90-i*2}" for i in range(25)))
        goto("#overview")
        check("[10] While a new file is only staged, the old dataset stays labelled as active", "first.csv" in view_text() and "staged but not analysed" in view_text())
        goto("#data")
        run_staged()
        second = cards()
        check("[10] Second dataset replaces first: obs 25 (was 20), different current value", second["Observations"] == "25" and first["Observations"] == "20" and second["Current value"] != first["Current value"], f"{first} / {second}")
        check("[10] No trace of the first file on any page", "first.csv" not in page.inner_text("#view"))
        for pg in ("lab", "predict", "decision", "reports"):
            goto("#" + pg)
            check(f"[10] Page '{pg}' renders results for second.csv only", "first.csv" not in view_text() and "No results" not in view_text() and len(view_text()) > 200)

        # drag and drop + remove file + upload again without refresh -----------------------------------------------------------
        goto("#data")
        page.evaluate("""() => {const dt=new DataTransfer();dt.items.add(new File(["time_minutes,cpu_utilization\\n"+Array.from({length:12},(_,i)=>i+","+(50+i)).join("\\n")],"dropped.csv",{type:"text/csv"}));
          const z=document.querySelector('#drop');['dragenter','dragover','drop'].forEach(t=>z.dispatchEvent(new DragEvent(t,{dataTransfer:dt,bubbles:true,cancelable:true})))}""")
        page.wait_for_function("document.querySelector('#drop') && document.querySelector('#drop').innerText.includes('dropped.csv')")
        check("[DnD] Drag-and-drop stages the file", "12" in view_text() and "dropped.csv" in view_text())
        page.click("button:has-text('Remove file')")
        check("[Remove] Remove file clears the staged file but keeps the active dataset", "Drop a CSV file here" in page.inner_text("#drop") and "second.csv" in view_text())
        upload("dropped.csv", "time_minutes,cpu_utilization\n" + "\n".join(f"{i},{50+i}" for i in range(12)))
        check("[Remove] The same file can be uploaded again without a page refresh", "dropped.csv" in page.inner_text("#drop"))

        # 11. reset analysis / clear dataset -----------------------------------------------------------------------------------
        goto("#data")
        page.click("button:has-text('Reset analysis')")
        goto("#overview")
        check("[11] Reset analysis clears the results (no stale numbers)", "Analysis not run yet" in view_text() and not page.query_selector("#view .cards"))
        page.click("button:has-text('Run analysis')")
        page.wait_for_selector("#view .cards")
        check("[11] Analysis can be re-run after reset", cards()["Observations"] == "25")
        goto("#data")
        page.click("button:has-text('Clear dataset')")
        goto("#overview")
        check("[11] Clear dataset empties the dashboard", "No dataset loaded" in view_text())
        goto("#lab")
        check("[11] Other pages show an empty state, not an error", "No dataset loaded" in view_text())
        goto("#data")
        page.click("#view button:has-text('Return to demo dataset') >> nth=0")
        page.wait_for_selector("#busy:not(.on)", state="attached")
        goto("#overview")
        check("[11] Return to demo dataset restores the original demo results", cards().get("Current value") == demo_current and cards()["Observations"] == "60")

        # 12. synthetic data ---------------------------------------------------------------------------------------------------------
        goto("#data")
        page.fill("#seed", "7")
        page.fill("#nn", "50")
        page.click("button:has-text('Generate synthetic dataset')")
        page.wait_for_function("document.querySelector('#toasts').innerText.includes('Synthetic dataset')")
        goto("#overview")
        c = cards()
        check("[12] Synthetic dataset (seed 7, n 50) generated and analysed", c["Observations"] == "50" and "seed=7" in view_text(), str(c))
        goto("#data")
        page.fill("#nn", "5")
        page.click("button:has-text('Generate synthetic dataset')")
        check("[12] Invalid synthetic N rejected with a message", "between 40 and 100" in toast_text())

        # extras -----------------------------------------------------------------------------------------------------------------------
        upload("euro.csv", sample("data/samples/european_semicolon_datetime.csv"))
        check("[X] Semicolon + decimal-comma + date-time CSV detected", "Decimal comma detected" in view_text() and page.input_value("#m_time") == "Zeitstempel")
        run_staged()
        check("[X] ...and analysed (40 records)", cards()["Observations"] == "40")
        upload("notime.csv", sample("data/samples/no_time_column.csv"))
        check("[X] No time column: user is told the row index is used", "row index" in view_text().lower() and page.input_value("#m_time") == "__index__")
        run_staged()
        goto("#data")
        check("[X] Active dataset shows time axis as row index", "row index" in view_text())

        evil = '<img src=x onerror="window.__xss=1">.csv'
        upload(evil, "time_minutes,cpu_utilization\n" + "\n".join(f"{i},{40+i}" for i in range(10)))
        run_staged()
        goto("#data")
        check("[X] File names are HTML-escaped (no script injection)", page.evaluate("window.__xss") is None and page.query_selector("#view img") is None)
        upload("xsscell.csv", 'time_minutes,cpu_utilization,note\n' + "\n".join(f'{i},{40+i},"<b onmouseover=1>x</b>"' for i in range(10)))
        check("[X] Cell contents are escaped in the preview", page.query_selector("table.pv b") is None)

        # large file within the limit: performance + correctness --------------------------------------------------------------------------
        random.seed(3)
        lines, size, i = ["time_minutes,cpu_utilization"], 0, 0
        while size < 1_900_000:
            y = 40 + 0.0004 * i + 8 * math.sin(i / 50) + random.gauss(0, 0.5)
            ln = f"{i},{'' if i % 997 == 0 else round(y + (35 if i % 1499 == 0 else 0), 3)}"
            lines.append(ln)
            size += len(ln) + 1
            i += 1
        t1 = time.time()
        upload("large.csv", "\n".join(lines))
        run_staged()
        dt = time.time() - t1
        c = cards()
        check(f"[X] ~1.9 MB file ({i} rows) analysed in the browser in {dt:.1f}s", c["Observations"] == str(i) and dt < 120, str(c))
        goto("#lab")
        check("[X] Large file: Lab renders", "G · ODE" in view_text())
        goto("#overview")
        check("[X] Large file: chart is decimated (<= ~3000 SVG nodes)", page.evaluate("document.querySelectorAll('#view svg circle, #view svg path').length") < 3200)

        # responsive layout ---------------------------------------------------------------------------------------------------------------
        page.set_viewport_size({"width": 390, "height": 800})
        goto("#data")
        overflow = page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth + 2")
        check("[UI] No horizontal page overflow at phone width (390 px)", not overflow)
        page.set_viewport_size({"width": 1280, "height": 900})

        # console errors --------------------------------------------------------------------------------------------------------------------------
        check("No JavaScript console errors or uncaught exceptions during the whole run", not errors, "; ".join(errors[:5]))
        browser.close()
    srv.shutdown()
    passed = sum(1 for r in RESULTS if r[0])
    print(f"\n{passed}/{len(RESULTS)} browser checks passed in {time.time() - t0:.0f}s")
    sys.exit(0 if passed == len(RESULTS) else 1)


if __name__ == "__main__":
    main()
