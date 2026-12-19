"""Dataset loading for SMART MONITOR: CSV parsing, column detection / mapping and validation.

Pure standard library (runs in CPython and in the browser via Pyodide).

Rules this module follows
* The uploaded text is never modified. Parsing only *interprets* values, and every
  interpretation (decimal comma, '%' suffix, resolved duplicates, skipped rows ...) is
  reported back to the user in the validation report.
* Recoverable problems are reported as checks; blocking problems stop the analysis with a
  clear message instead of raising an obscure exception.
"""
import csv
import datetime as _dt
import io
import math
import re
import statistics

MAX_CHARS = 2_000_000          # 2 MB processing limit (unchanged from the original project)
MIN_ROWS = 5                   # minimum number of data rows
MIN_VALID = 5                  # minimum number of usable (numeric) measurements
PREVIEW_ROWS = 20
INDEX = "__index__"            # sentinel: "no time column, use the row index"

TIME_UNITS = {"minutes": "min", "seconds": "s", "hours": "h", "days": "days", "units": "units"}
_UNIT_SECONDS = {"seconds": 1.0, "minutes": 60.0, "hours": 3600.0, "days": 86400.0}

_NUM_RE = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")
_DECCOMMA_RE = re.compile(r"^[+-]?\d+,\d+$")
_DECDOT_RE = re.compile(r"^[+-]?\d+\.\d+$")
_SLASH_RE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2}))?)?$")
_MISSING_MARKERS = {"", "na", "n/a", "nan", "null", "none", "-", "--", "?", "missing", "nil"}


# --------------------------------------------------------------------------- helpers
def _norm(name):
    return re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")


def _tokens(name):
    return set(t for t in _norm(name).split("_") if t)


def _is_missing_marker(s):
    return s.strip().lower() in _MISSING_MARKERS


def _to_number(s, dec_comma=False):
    """Strict number parser. Returns (float|None, note) where note is 'pct' if a % suffix was dropped."""
    if s is None:
        return None, ""
    s = s.strip().strip('"').strip()
    if not s:
        return None, ""
    note = ""
    if s.endswith("%"):
        s, note = s[:-1].strip(), "pct"
    if dec_comma and _DECCOMMA_RE.match(s):
        s = s.replace(",", ".")
    if not _NUM_RE.match(s):
        return None, ""
    try:
        v = float(s)
    except ValueError:
        return None, ""
    return (v, note) if math.isfinite(v) else (None, "")


def _parse_datetime(s, day_first=True):
    """Parse a date/time string to a naive datetime (UTC if a zone was given). None if not recognised."""
    s = s.strip().strip('"').strip()
    if not s or len(s) > 40:
        return None
    m = _SLASH_RE.match(s)
    try:
        if m:
            a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            d, mo = (a, b) if day_first else (b, a)
            return _dt.datetime(y, mo, d, int(m.group(4) or 0), int(m.group(5) or 0), int(m.group(6) or 0))
        if re.match(r"^\d{4}/\d{1,2}/\d{1,2}", s):
            s = s.replace("/", "-", 2)
        if not re.match(r"^\d{4}-\d{1,2}-\d{1,2}", s):
            return None
        s = re.sub(r"^(\d{4})-(\d{1,2})-(\d{1,2})", lambda k: f"{k.group(1)}-{int(k.group(2)):02d}-{int(k.group(3)):02d}", s)
        d = _dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is not None:
        d = d.astimezone(_dt.timezone.utc).replace(tzinfo=None)
    return d


def _slash_day_first(values):
    """Decide dd/mm vs mm/dd for slash dates. Returns (day_first, ambiguous)."""
    a_gt12 = b_gt12 = False
    seen = False
    for v in values:
        m = _SLASH_RE.match(v.strip())
        if m:
            seen = True
            a_gt12 |= int(m.group(1)) > 12
            b_gt12 |= int(m.group(2)) > 12
    if not seen or a_gt12 == b_gt12:
        return True, seen and not a_gt12
    return a_gt12, False


# --------------------------------------------------------------------------- raw CSV table
_CACHE = {}


def _sniff_delimiter(lines):
    best, best_score = ",", 0
    for d in (",", ";", "\t", "|"):
        try:
            counts = [len(r) for r in csv.reader(lines, delimiter=d)]
        except csv.Error:
            continue
        counts = [c for c in counts if c]
        if not counts:
            continue
        modal = max(set(counts), key=counts.count)
        score = counts.count(modal) * (modal - 1) if modal > 1 else 0
        if score > best_score:
            best, best_score = d, score
    return best


def read_table(text):
    """Read CSV text into a table dict. Raises ValueError for fatal problems (empty, binary, malformed)."""
    if not isinstance(text, str):
        raise ValueError("file content could not be read as text")
    key = (len(text), hash(text))
    if key in _CACHE:
        return _CACHE[key]
    if len(text) > MAX_CHARS:
        raise ValueError("file too large (limit 2 MB)")
    if text.startswith("\ufeff"):
        text = text[1:]
    if "\x00" in text:
        raise ValueError("this looks like a binary file, not a CSV text file")
    if not text.strip():
        raise ValueError("the file is empty")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln for ln in text.split("\n", 60)[:60] if ln.strip()]
    delim = _sniff_delimiter(lines[:30])
    rows, linenos, blank = [], [], 0
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delim, strict=True)
    try:
        for r in reader:
            if not r or all(not c.strip() for c in r):
                blank += 1
                continue
            rows.append(r)
            linenos.append(reader.line_num)
    except csv.Error as e:
        raise ValueError(f"malformed CSV near line {reader.line_num}: {e}")
    if not rows:
        raise ValueError("the file has no content")
    notes = []
    first = rows[0]
    dec_comma_probe = delim != ","
    headerless = all(_to_number(c, dec_comma_probe)[0] is not None for c in first if c.strip()) and any(c.strip() for c in first)
    if headerless:
        header = [f"column_{i + 1}" for i in range(len(first))]
        data, dl = rows, linenos
        notes.append("No header row detected (first row is numeric): columns were named column_1, column_2, ...")
    else:
        header = [c.strip() for c in first]
        data, dl = rows[1:], linenos[1:]
        fixed, seen = [], {}
        for i, h in enumerate(header):
            base = h or f"column_{i + 1}"
            seen[base] = seen.get(base, 0) + 1
            fixed.append(base if seen[base] == 1 else f"{base}_{seen[base]}")
        if fixed != header:
            notes.append("Blank or duplicate column names were made unique.")
        header = fixed
    if not data:
        raise ValueError("the file has a header but no data rows")
    width = len(header)
    ragged = [ln for r, ln in zip(data, dl) if len(r) != width]
    if len(ragged) > 0.2 * len(data):
        raise ValueError(f"malformed CSV: {len(ragged)} of {len(data)} rows do not have {width} fields "
                         f"(first at line {ragged[0]})")
    if ragged:
        notes.append(f"{len(ragged)} row(s) had a different number of fields than the header "
                     f"(first at line {ragged[0]}); missing cells were treated as blank and extra cells ignored.")
        data = [(r + [""] * width)[:width] for r in data]
    # decimal comma (European exports): only with a non-comma delimiter, and only if no dot-decimals occur
    dec_comma = False
    if delim != ",":
        sample = [c.strip() for r in data[:300] for c in r]
        if any(_DECCOMMA_RE.match(c) for c in sample) and not any(_DECDOT_RE.match(c) for c in sample):
            dec_comma = True
            notes.append("Decimal comma detected: values such as 12,5 are read as 12.5.")
    table = {"header": header, "rows": data, "lines": dl, "delimiter": delim, "headerless": headerless,
             "blank_rows": blank, "notes": notes, "dec_comma": dec_comma, "ragged": len(ragged)}
    _CACHE.clear()
    _CACHE[key] = table
    return table


# --------------------------------------------------------------------------- column profiling
def profile_columns(table):
    if "profiles" in table:
        return table["profiles"]
    rows, dec = table["rows"], table["dec_comma"]
    n = len(rows)
    out = []
    for j, name in enumerate(table["header"]):
        col = [r[j] for r in rows]
        blank = sum(1 for c in col if _is_missing_marker(c))
        nums = [_to_number(c, dec)[0] for c in col]
        n_num = sum(v is not None for v in nums)
        nonblank = n - blank
        day_first, _amb = _slash_day_first(col)
        n_dt = 0
        if n_num < 0.5 * max(nonblank, 1):
            n_dt = sum(1 for c in col if c.strip() and _parse_datetime(c, day_first) is not None)
        if nonblank == 0:
            kind = "empty"
        elif n_num >= 0.8 * nonblank:
            kind = "numeric"
        elif n_dt >= 0.8 * nonblank:
            kind = "datetime"
        else:
            kind = "text"
        vals = [v for v in nums if v is not None]
        mono = len(vals) == n and all(vals[i + 1] > vals[i] for i in range(n - 1)) if n > 1 else False
        integer_seq = bool(vals) and all(float(v).is_integer() for v in vals[:50])
        out.append({"name": name, "kind": kind, "numeric": n_num, "numeric_frac": n_num / n if n else 0.0,
                    "blank": blank, "text": max(nonblank - (n_dt if kind == "datetime" else n_num), 0),
                    "datetime": n_dt, "increasing": bool(mono), "integer_like": integer_seq,
                    "min": min(vals) if vals else None, "max": max(vals) if vals else None,
                    "sample": next((c.strip() for c in col if c.strip()), "")})
    table["profiles"] = out
    return out


# --------------------------------------------------------------------------- automatic detection
_TIME_NUM_TOK = {"time", "elapsed", "epoch", "minute", "minutes", "min", "second", "seconds", "sec", "secs",
                 "hour", "hours", "hr", "day", "days", "t", "tick", "step"}
_TIME_DT_TOK = {"timestamp", "datetime", "date", "ts", "time"}
_TIME_WORDS = _TIME_NUM_TOK | {"s", "ms", "since", "start", "of", "in", "unix", "sample"}
_CPU_TOK = {"cpu"}
_USE_TOK = {"usage", "utilization", "utilisation", "util", "percent", "pct", "percentage", "load", "used"}
_VALUE_TOK = {"value", "measurement", "measured", "reading", "metric", "temperature", "temp", "level", "signal",
              "sensor", "observed", "y", "val"}
_TRUTH_EXACT = {"ground_truth", "groundtruth", "truth", "true_value", "reference", "reference_value", "gt"}
_STATUS_EXACT = {"measurement_status", "status", "flag", "quality", "data_quality", "label"}
_IDLIKE = {"id", "index", "idx", "row", "no", "num", "number", "seq", "sequence", "record"}


def _value_score(prof):
    toks = _tokens(prof["name"])
    if toks & _IDLIKE and prof["increasing"] and prof["integer_like"]:
        return -1
    if toks & _CPU_TOK and toks & _USE_TOK:
        return 100, "name looks like CPU usage"
    if toks & _CPU_TOK:
        return 90, "name mentions CPU"
    if toks & {"utilization", "utilisation", "util", "usage", "load"}:
        return 80, "name looks like utilization / usage"
    if toks & {"percent", "pct", "percentage"}:
        return 75, "name looks like a percentage"
    if toks & _VALUE_TOK:
        return 60, "name looks like a measurement"
    return 20, "numeric column"


def detect_columns(table, profiles=None):
    """Suggest the time / value / ground-truth / status columns. Never raises."""
    profs = profiles or profile_columns(table)
    by = {p["name"]: p for p in profs}
    notes, used = [], set()
    sug = {"time": INDEX, "value": None, "truth": None, "status": None,
           "time_unit": "auto", "ambiguous": False, "ambiguous_time": False, "notes": notes}

    # ---- time
    cands = []
    for p in profs:
        toks, nm = _tokens(p["name"]), _norm(p["name"])
        if p["kind"] == "numeric":
            if nm == "time_minutes":
                cands.append((100, p, "exact standard name time_minutes"))
            elif toks <= _TIME_WORDS and toks & _TIME_NUM_TOK:
                cands.append((70 + (10 if p["increasing"] else 0), p, "name looks like a time column"))
            elif toks & {"timestamp", "epoch", "ts"}:
                cands.append((60 + (10 if p["increasing"] else 0), p, "numeric timestamp"))
        elif p["kind"] == "datetime":
            cands.append((50 + (10 if toks & (_TIME_DT_TOK) else 0), p, "date/time text column"))
    if not cands:   # unlabelled but strictly increasing numeric column, while another numeric column remains
        others = [p for p in profs if p["kind"] == "numeric" and p["numeric_frac"] >= 0.5]
        for p in profs:
            if (p["kind"] == "numeric" and p["increasing"] and p["numeric_frac"] == 1.0 and not _tokens(p["name"]) & _IDLIKE
                    and any(o is not p and not (o["increasing"] and o["integer_like"]) for o in others)):
                cands.append((40, p, "strictly increasing numbers, no recognisable name"))
                break
    cands.sort(key=lambda c: -c[0])
    if cands:
        best = cands[0]
        sug["time"] = best[1]["name"]
        used.add(best[1]["name"])
        notes.append(f"Time column: '{best[1]['name']}' ({best[2]}).")
        if best[0] == 40:
            sug["ambiguous_time"] = True
            notes.append("This time column was guessed from its values only - please confirm the selection.")
        if len(cands) > 1 and cands[1][0] == best[0]:
            sug["ambiguous_time"] = True
            notes.append("Several columns could be the time axis - please confirm the selection.")
    else:
        notes.append("No time column found: the row index will be used as time (assumes evenly spaced samples).")

    # ---- ground truth / status (exact, high confidence names only)
    for p in profs:
        nm, toks = _norm(p["name"]), _tokens(p["name"])
        if p["name"] in used:
            continue
        if sug["truth"] is None and p["kind"] == "numeric" and (nm in _TRUTH_EXACT or {"ground", "truth"} <= toks):
            sug["truth"] = p["name"]
            used.add(p["name"])
            notes.append(f"Ground truth: '{p['name']}' (used for validation only).")
    for p in profs:
        nm, toks = _norm(p["name"]), _tokens(p["name"])
        if p["name"] in used:
            continue
        if sug["status"] is None and (nm in _STATUS_EXACT or "status" in toks):
            sug["status"] = p["name"]
            used.add(p["name"])
            notes.append(f"Status labels: '{p['name']}'.")

    # ---- measurement column
    vc = []
    for p in profs:
        if p["name"] in used or p["kind"] != "numeric" or p["numeric_frac"] < 0.5:
            continue
        sc = _value_score(p)
        if sc == -1:
            continue
        vc.append((sc[0], p, sc[1]))
    vc.sort(key=lambda c: (-c[0], table["header"].index(c[1]["name"])))
    if vc:
        sug["value"] = vc[0][1]["name"]
        notes.append(f"Measurement column: '{sug['value']}' ({vc[0][2]}).")
        if len(vc) > 1 and (vc[1][0] == vc[0][0] or vc[0][0] <= 20):
            sug["ambiguous"] = True
            notes.append("Several numeric columns could be the measurement - please confirm the selection.")
    else:
        notes.append("No numeric measurement column could be detected - please select one.")
    return sug


# --------------------------------------------------------------------------- inspection (for the UI)
def inspect_csv(text, name="upload"):
    """Parse the file and describe it: columns, preview, suggested mapping, parse notes."""
    table = read_table(text)
    profs = profile_columns(table)
    sug = detect_columns(table, profs)
    n = len(table["rows"])
    return {"name": name, "n_rows": n, "n_cols": len(table["header"]), "delimiter": table["delimiter"],
            "columns": profs, "header": table["header"], "suggest": sug,
            "preview": {"lines": table["lines"][:PREVIEW_ROWS], "rows": table["rows"][:PREVIEW_ROWS]},
            "notes": table["notes"], "blank_rows": table["blank_rows"], "headerless": table["headerless"],
            "decimal_comma": table["dec_comma"]}


# --------------------------------------------------------------------------- building a dataset
def _check(level, title, detail=""):
    return {"level": level, "title": title, "detail": detail}


def _examples(lines, k=3):
    s = ", ".join(str(x) for x in lines[:k])
    return f"line {s}" if len(lines[:k]) == 1 else f"lines {s}" + (" ..." if len(lines) > k else "")


def evaluate(text, name, mapping=None):
    """Apply a column mapping. Returns (ds | None, report). ds is None when blocking errors exist.

    mapping keys: time (column | INDEX), value, truth, status (column | None),
    time_unit ('auto'|'minutes'|'seconds'|'hours'|'days'|'units'),
    duplicates ('error'|'first'|'last'|'mean'), unsorted ('error'|'sort'), bad_time ('error'|'skip').
    """
    table = read_table(text)
    profs = profile_columns(table)
    by = {p["name"]: p for p in profs}
    header, rows, lines = table["header"], table["rows"], table["lines"]
    sug = detect_columns(table, profs)
    m = dict(mapping or {})
    for key in ("time", "value", "truth", "status"):
        if key not in m:
            m[key] = sug[key]
    for key, dflt in (("time_unit", "auto"), ("duplicates", "error"), ("unsorted", "error"), ("bad_time", "error")):
        m.setdefault(key, dflt)
    for key in ("truth", "status", "value"):
        if m[key] in ("", None):
            m[key] = None
    if m["time"] in ("", None):
        m["time"] = INDEX
    checks, issues = [], []
    report = {"ok": False, "checks": checks, "issues": issues, "stats": {}, "mapping": m}
    err = lambda t, d="": checks.append(_check("error", t, d))
    warn = lambda t, d="": checks.append(_check("warn", t, d))
    info = lambda t, d="": checks.append(_check("info", t, d))
    good = lambda t, d="": checks.append(_check("ok", t, d))

    n = len(rows)
    for note in table["notes"]:
        info("File reading", note)
    good("File structure", f"{n} data rows, {len(header)} columns, delimiter {repr(table['delimiter'])}.")
    if n < MIN_ROWS:
        err("Too few records", f"{n} data row(s) found; at least {MIN_ROWS} are required.")
        return None, report

    # ---- column selection checks
    for role in ("time", "value", "truth", "status"):
        c = m[role]
        if c not in (None, INDEX) and c not in by:
            err("Unknown column", f"The {role} column '{c}' is not in the file.")
            return None, report
    chosen = [m[r] for r in ("time", "value", "truth", "status") if m[r] not in (None, INDEX)]
    if len(set(chosen)) != len(chosen):
        err("Column conflict", "The same column was selected for more than one role.")
        return None, report
    if not m["value"]:
        err("No measurement column", "No numeric measurement column was found or selected. Choose the column to analyse.")
        return None, report
    vp = by[m["value"]]
    if vp["numeric_frac"] < 0.5:
        err("Measurement column is not numeric",
            f"Only {vp['numeric']} of {n} values in '{m['value']}' are numbers (example: '{vp['sample']}'). Choose a numeric column.")
        return None, report
    if m["truth"] and by[m["truth"]]["numeric"] == 0:
        warn("Ground truth column has no numbers", f"'{m['truth']}' will be ignored.")

    dec = table["dec_comma"]
    # ---- time axis
    day_first = True
    if m["time"] == INDEX:
        mode = "index"
        info("Time axis", "No time column selected: the row index (0, 1, 2, ...) is used as time. This assumes evenly spaced samples.")
    else:
        tp = by[m["time"]]
        mode = "datetime" if tp["kind"] == "datetime" else "numeric"
        if tp["kind"] not in ("numeric", "datetime"):
            err("Time column is not usable", f"'{m['time']}' contains neither numbers nor recognisable dates (example: '{tp['sample']}'). "
                "Dates must look like 2026-01-31 14:05:00; or choose the row index.")
            return None, report
        if mode == "datetime":
            day_first, amb = _slash_day_first([r[header.index(m["time"])] for r in rows])
            if amb:
                warn("Ambiguous date format", "Dates like 03/04/2026 could be day/month or month/day; day/month was assumed.")

    jt, jv = (header.index(m["time"]) if m["time"] != INDEX else None), header.index(m["value"])
    jg = header.index(m["truth"]) if m["truth"] else None
    js = header.index(m["status"]) if m["status"] else None

    recs = []      # [t, y, truth, status, line, order]
    bad_time_lines, pct_seen = [], False
    blank_y = bad_y = 0
    bad_y_examples = []
    for i, r in enumerate(rows):
        if jt is None:
            tv = float(i)
        elif mode == "numeric":
            tv = _to_number(r[jt], dec)[0]
        else:
            tv = _parse_datetime(r[jt], day_first)
        if jt is not None and tv is None:
            bad_time_lines.append(lines[i])
            continue
        yv, note = _to_number(r[jv], dec)
        pct_seen |= note == "pct"
        if yv is None:
            if _is_missing_marker(r[jv]):
                blank_y += 1
            else:
                bad_y += 1
                if len(bad_y_examples) < 3:
                    bad_y_examples.append(r[jv].strip()[:20])
        gv = _to_number(r[jg], dec)[0] if jg is not None else None
        recs.append([tv, yv, gv, (r[js].strip() if js is not None else ""), lines[i], i])

    if bad_time_lines:
        issues.append("bad_time")
        txt = f"{len(bad_time_lines)} row(s) have a missing or invalid time value in '{m['time']}' ({_examples(bad_time_lines)})."
        if m["bad_time"] == "skip":
            warn("Invalid timestamps skipped", txt + " Those rows are excluded from the analysis (the file itself is unchanged).")
        else:
            err("Invalid timestamps", txt + " Choose 'skip those rows' below, fix the file, or select another time column.")
    elif jt is not None:
        good("Time values", f"All {len(recs)} timestamps in '{m['time']}' are valid.")

    # ---- datetime -> numeric axis
    unit_key = m["time_unit"]
    if mode == "datetime" and recs and not (bad_time_lines and m["bad_time"] == "error"):
        base = min(r[0] for r in recs)
        secs = [(r[0] - base).total_seconds() for r in recs]
        if unit_key == "auto":
            sorted_s = sorted(secs)
            gaps = [b - a for a, b in zip(sorted_s, sorted_s[1:]) if b > a]
            med = statistics.median(gaps) if gaps else 60.0
            unit_key = "days" if med >= 86400 else "hours" if med >= 3600 else "minutes" if med >= 60 else "seconds"
        if unit_key not in _UNIT_SECONDS:
            unit_key = "minutes"
        for r, s in zip(recs, secs):
            r[0] = s / _UNIT_SECONDS[unit_key]
        info("Time axis", f"Dates converted to {unit_key} since the first record ({base.isoformat(sep=' ')}).")
    elif mode == "numeric":
        if unit_key == "auto":
            toks = _tokens(m["time"])
            unit_key = ("minutes" if toks & {"minute", "minutes", "min"} else "seconds" if toks & {"second", "seconds", "sec", "secs", "s"}
                        else "hours" if toks & {"hour", "hours", "hr"} else "days" if toks & {"day", "days"} else "units")
    elif mode == "index":
        unit_key = "units"
    time_unit = "samples" if mode == "index" else TIME_UNITS.get(unit_key, "units")

    if bad_time_lines and m["bad_time"] == "error":
        report["stats"] = {"rows": n}
        return None, report

    # ---- ordering
    out_of_order = [recs[i + 1][4] for i in range(len(recs) - 1) if recs[i + 1][0] < recs[i][0]]
    if out_of_order:
        issues.append("unsorted")
        txt = f"{len(out_of_order)} record(s) are earlier than the one before them ({_examples(out_of_order)})."
        if m["unsorted"] == "sort":
            warn("Records re-ordered by time", txt + " They are sorted by time for analysis (the file is unchanged).")
            recs.sort(key=lambda r: (r[0], r[5]))
        else:
            err("Time is not in increasing order", txt + " Choose 'sort by time' below or fix the file.")
    elif mode != "index" and len(recs) > 1:
        good("Time order", "Time values are in increasing order.")

    # ---- duplicates
    seen, dup_lines = {}, []
    for r in recs:
        if r[0] in seen:
            dup_lines.append(r[4])
        seen[r[0]] = seen.get(r[0], 0) + 1
    if dup_lines:
        issues.append("duplicates")
        txt = f"{len(dup_lines)} record(s) repeat an earlier timestamp ({_examples(dup_lines)})."
        pol = m["duplicates"]
        if pol == "error":
            err("Duplicate timestamps", txt + " Choose how to resolve them below (keep first, keep last, or average).")
        elif not any(c["level"] == "error" for c in checks):
            groups, order = {}, []
            for r in recs:
                if r[0] not in groups:
                    groups[r[0]] = []
                    order.append(r[0])
                groups[r[0]].append(r)
            merged = []
            for tk in order:
                g = groups[tk]
                if pol == "first":
                    merged.append(g[0])
                elif pol == "last":
                    merged.append(g[-1])
                else:
                    ys = [x[1] for x in g if x[1] is not None]
                    gs = [x[2] for x in g if x[2] is not None]
                    merged.append([tk, sum(ys) / len(ys) if ys else None, sum(gs) / len(gs) if gs else None, g[0][3], g[0][4], g[0][5]])
            recs = merged
            label = {"first": "first record kept", "last": "last record kept", "mean": "values averaged"}[pol]
            warn("Duplicate timestamps resolved", txt + f" Resolution: {label}. The file itself is unchanged.")
    elif recs:
        good("Duplicate timestamps", "None.")

    if any(c["level"] == "error" for c in checks):
        report["stats"] = {"rows": n, "usable": len(recs)}
        return None, report

    # ---- measurements
    ys = [r[1] for r in recs]
    valid = [v for v in ys if v is not None]
    if blank_y:
        warn("Missing measurements", f"{blank_y} blank/NA value(s) in '{m['value']}' - they are treated as missing and estimated by interpolation.")
    if bad_y:
        warn("Non-numeric measurements", f"{bad_y} value(s) in '{m['value']}' are not numbers (e.g. {', '.join(repr(x) for x in bad_y_examples)}) - treated as missing.")
    if not blank_y and not bad_y:
        good("Measurements", f"All {len(recs)} values in '{m['value']}' are numeric.")
    if pct_seen:
        info("Percent signs", "Values written like 45% were read as 45.")
    if len(recs) < MIN_ROWS:
        err("Too few records", f"{len(recs)} usable record(s) remain; at least {MIN_ROWS} are required.")
    elif len(valid) < MIN_VALID:
        err("Too few valid measurements", f"Only {len(valid)} numeric value(s) in '{m['value']}'; at least {MIN_VALID} are required.")
    elif len(set(valid)) == 1:
        warn("Constant measurements", "All valid values are identical, so trend, crossings and anomalies will be trivial.")
    if valid and "percent" in _unit_for(m["value"], valid) and (min(valid) < 0 or max(valid) > 100):
        warn("Values outside 0-100", f"'{m['value']}' looks like a percentage but ranges from {min(valid):g} to {max(valid):g}.")

    # ---- spacing
    if len(recs) >= 2 and not any(c["level"] == "error" for c in checks):
        d = [recs[i + 1][0] - recs[i][0] for i in range(len(recs) - 1)]
        uniform = max(d) - min(d) <= 1e-9 * max(1.0, abs(max(d)))
        if uniform:
            good("Sampling interval", f"Evenly spaced: {d[0]:g} {time_unit}.")
        else:
            info("Unequal time intervals", f"Spacing ranges from {min(d):g} to {max(d):g} {time_unit} (median {statistics.median(d):g}). "
                 "All methods work; Simpson's rule needs equal spacing and will report that it is unavailable.")
    if jg is not None and by[m["truth"]]["numeric"]:
        tr = sum(r[2] is not None for r in recs)
        info("Ground truth", f"{tr} record(s) have a ground-truth value; it is used for validation only, never by the algorithms.")

    report["stats"] = {"rows": n, "usable": len(recs), "valid": len(valid), "missing_blank": blank_y,
                       "non_numeric": bad_y, "duplicates": len(dup_lines), "out_of_order": len(out_of_order),
                       "invalid_time": len(bad_time_lines)}
    if any(c["level"] == "error" for c in checks):
        return None, report
    report["ok"] = True
    unit_sym = "%" if "percent" in _unit_for(m["value"], valid) else ""
    ds = {"name": name, "column": m["value"], "t": [r[0] for r in recs], "y": ys,
          "truth": [r[2] for r in recs], "status": [r[3] for r in recs],
          "time_column": None if mode == "index" else m["time"], "time_mode": mode, "time_unit": time_unit,
          "truth_column": m["truth"], "status_column": m["status"], "value_unit": unit_sym, "source": "upload",
          "lines": [r[4] for r in recs],
          "warnings": [c["title"] + ": " + c["detail"] for c in checks if c["level"] in ("warn", "info")]}
    return ds, report


def _unit_for(column, values):
    """'percent' if the column name looks like a utilisation/percentage, else ''."""
    return "percent" if _tokens(column) & (_USE_TOK | _CPU_TOK) - {"load", "used"} else ""


def default_mapping(text):
    """Auto-detected mapping (used by the CLI and by parse_csv)."""
    return {k: v for k, v in detect_columns(read_table(text)).items() if k in ("time", "value", "truth", "status")}
