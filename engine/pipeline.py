"""Integration layer (Module H). Pure stdlib; runs in CPython and in the browser via Pyodide.
All numerics come from numerical_methods/*; this file only orchestrates and validates.
CSV reading, column detection and validation live in dataset_loader.py."""
import bisect, json, math, random, statistics, traceback
from numerical_methods.confidence import report_error
from numerical_methods.interpolation import interpolate
from numerical_methods.regression import line_fit
from numerical_methods.root_finding import bisection, newton
from numerical_methods.differentiation import (forward_difference, backward_difference,
                                               central_difference, second_derivative)
from numerical_methods.integration import trapz, simpson
from numerical_methods.ode import euler_solve, rk4_solve, load_model
import dataset_loader
from dataset_loader import MAX_CHARS  # noqa: F401  (2 MB limit, re-exported for compatibility)

MAX_FILLS = 500   # detail rows kept per result for estimated points (all points are still estimated)


def parse_csv(text, name="upload", mapping=None):
    """Validate and read a CSV into a dataset dict. Values are never modified.
    Columns are auto-detected unless `mapping` is given. Raises ValueError with a readable message."""
    ds, rep = dataset_loader.evaluate(text, name, mapping)
    if ds is None:
        errs = [c for c in rep["checks"] if c["level"] == "error"]
        raise ValueError(errs[0]["title"] + (": " + errs[0]["detail"] if errs[0]["detail"] else "") if errs else "invalid dataset")
    return ds


def generate(seed=42, n=60, noise=0.02):
    if not (40 <= n <= 100):
        raise ValueError("n must be between 40 and 100")
    rng = random.Random(seed)
    t = [float(i) for i in range(n)]
    truth = [min(100.0, max(0.0, 35 + 0.35 * x + 8 * math.sin(2 * math.pi * x / 30))) for x in t]
    y = [round(min(100.0, max(0.0, v * (1 + rng.gauss(0, noise)))), 3) for v in truth]
    original = list(y)
    status = ["ok"] * n
    miss, bad = n * 4 // 9, n * 13 // 18
    y[miss], status[miss] = None, "missing"
    y[bad], status[bad] = round(min(100.0, y[bad] + 30.0), 3), "corrupted"
    return {"name": f"Synthetic CPU (seed={seed})", "column": "cpu_utilization", "t": t, "y": y,
            "truth": [round(v, 3) for v in truth], "status": status, "original": original,
            "modified": {"missing": miss, "corrupted": bad}, "time_unit": "min", "time_mode": "column",
            "value_unit": "%", "source": "synthetic", "warnings": []}


def detect_anomalies(y):
    """Local-median rule on index neighbours (+-3); uses measurements only (never ground truth). O(n)."""
    n = len(y)
    dev = {}
    for i in range(n):
        if y[i] is None:
            continue
        nb = [y[j] for j in range(max(0, i - 3), min(n, i + 4)) if j != i and y[j] is not None]
        if len(nb) >= 3:
            dev[i] = y[i] - statistics.median(nb)
    if not dev:
        return []
    med = statistics.median(dev.values())
    mad = statistics.median(abs(d - med) for d in dev.values())
    vals = [v for v in y if v is not None]
    thr = max(5 * 1.4826 * mad, 0.1 * (max(vals) - min(vals)))
    return [i for i, d in dev.items() if abs(d - med) > thr]


def local_interpolate(xs, ys, x):
    """Module B applied to the nearest points only (xs strictly increasing).
    Gives exactly the same value / mode / confidence as interpolate() on all points, but in O(log n)."""
    k = bisect.bisect_left(xs, x)
    lo, hi = max(0, k - 2), min(len(xs), k + 2)
    return interpolate(xs[lo:hi], ys[lo:hi], x)


def _spacing(t):
    d = [t[i + 1] - t[i] for i in range(len(t) - 1)]
    med = statistics.median(d)
    return {"min": min(d), "max": max(d), "median": med, "uniform": max(d) - min(d) <= 1e-9 * max(1.0, abs(max(d)))}


def _nice(x, sig=3):
    return float(f"{x:.{sig}g}")


def suggest_params(ds):
    """Sensible default parameters for a dataset, scaled to its time step and value range."""
    t, vals = ds["t"], sorted(v for v in ds["y"] if v is not None)
    sc = _nice(_spacing(t)["median"], 6)
    lo, hi = (vals[int(0.05 * (len(vals) - 1))], vals[int(0.95 * (len(vals) - 1))]) if vals else (0.0, 100.0)
    in_percent = bool(vals) and vals[0] >= 0 and vals[-1] <= 100
    if in_percent and lo <= 50 <= hi:
        th = 50.0
    else:
        th = _nice((lo + hi) / 2)
    return {"tol": 0.05, "threshold": th, "horizon": _nice(30 * sc, 6), "k": _nice(0.2 / sc, 6), "H": _nice(10 * sc, 6),
            "step": sc}


def _run(fn):
    try:
        return fn()
    except ValueError as e:
        return {"error": str(e)}


def _raises(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


def validation_suite():
    out = []
    add = lambda n, ok, d: out.append({"name": n, "passed": bool(ok), "detail": d})
    r = report_error(104, 100, 0.05)
    add("1. 4% error, 5% tolerance accepted", r["accepted"], f"error {r['pct_error']:.2f}%")
    a, b = interpolate([0, 1, 2], [0, 10, 20], 1.5), interpolate([0, 1, 2], [0, 10, 20], 3)
    add("2. Interpolation vs extrapolation", a["mode"] == "interpolation" and b["mode"] == "extrapolation",
        f"1.5 -> {a['value']} ({a['mode']}, {a['confidence']['level']}); 3 -> {b['value']} ({b['mode']}, {b['confidence']['level']}, {b['confidence']['distance_outside']:g} outside)")
    add("3. Root interval without sign change rejected", _raises(lambda: bisection(lambda x: x * x + 1, 0, 2)), "f=x^2+1 on [0,2]")
    f, df = (lambda x: x * x - 2), (lambda x: 2 * x)
    rb, rn = bisection(f, 0, 2, 1e-10), newton(f, df, 1, 1e-10)
    add("4. Bisection and Newton both solve x^2-2=0", rb["converged"] and rn["converged"],
        f"bisection {rb['root']:.8f} ({rb['iterations']} it), newton {rn['root']:.8f} ({rn['iterations']} it)")
    add("5. Simpson rejects odd interval count", _raises(lambda: simpson([0, 1, 2, 3], [0, 1, 4, 9])), "3 intervals")
    fo, ex = load_model(0.5, 80)
    ok, det = True, []
    for h in (0.5, 0.1):
        _, ye = euler_solve(fo, 0, 20, h, 5)
        _, yr = rk4_solve(fo, 0, 20, h, 5)
        ee, er = abs(ye[-1] - ex(5, 20)), abs(yr[-1] - ex(5, 20))
        ok = ok and er < ee
        det.append(f"h={h}: Euler err {ee:.2e}, RK4 err {er:.2e}")
    add("6. Euler vs RK4 at h=0.5 and h=0.1 (RK4 more accurate)", ok, "; ".join(det))
    bad = [lambda: report_error(1, 1, -1), lambda: interpolate([1], [1], 1), lambda: line_fit([1, 1], [1, 2]),
           lambda: newton(f, df, 0), lambda: central_difference(math.sin, 0, 0), lambda: trapz([0, 0], [1, 1]),
           lambda: rk4_solve(fo, 0, 1, 0, 1)]
    add("7. Invalid inputs rejected by every method", all(_raises(b) for b in bad), f"{len(bad)} invalid calls rejected")
    e = {h: abs(central_difference(math.sin, 1.0, h) - math.cos(1.0)) for h in (1e-1, 1e-5, 1e-10)}
    add("8. Three h values: truncation then rounding error", e[1e-5] < e[1e-1] and e[1e-10] > e[1e-5],
        ", ".join(f"h={h:g}: {v:.2e}" for h, v in e.items()))
    return out


def analyze(ds, P):
    t, y, n = ds["t"], ds["y"], len(ds["t"])
    if n < 5 or len(y) != n:
        raise ValueError("need at least 5 records with equal-length time and value arrays")
    if any(t[i + 1] <= t[i] for i in range(n - 1)):
        raise ValueError("time column must be strictly increasing")
    truth = ds.get("truth") or [None] * n
    unit = ds.get("time_unit", "min")
    S = suggest_params(ds)
    sc = S["step"]                      # typical time step; all step sizes below are multiples of it
    tol = float(P.get("tol", S["tol"]))
    th = float(P.get("threshold", S["threshold"]))
    hz, k, H = float(P.get("horizon", S["horizon"])), float(P.get("k", S["k"])), float(P.get("H", S["H"]))
    if tol < 0 or hz <= 0 or k <= 0 or H <= 0:
        raise ValueError("tol >= 0, horizon > 0, k > 0 and H > 0 are required")
    miss = [i for i in range(n) if y[i] is None]
    anom = detect_anomalies(y)
    badset = set(miss) | set(anom)
    missset, anomset = set(miss), set(anom)
    good = [i for i in range(n) if i not in badset]
    if len(good) < 3:
        raise ValueError("not enough valid measurements (need at least 3 that are present and not anomalous)")
    gt, gy = [t[i] for i in good], [y[i] for i in good]
    cleaned, fills = list(y), []
    for i in sorted(badset):
        r = local_interpolate(gt, gy, t[i])
        cleaned[i] = r["value"]
        if len(fills) < MAX_FILLS:
            tr = truth[i]
            fills.append({"index": i, "t": t[i], "reason": "missing" if i in missset else "anomaly", "raw": y[i],
                          "estimate": r["value"], "mode": r["mode"], "confidence": r["confidence"], "neighbors": r["neighbors"], "formula": r["formula"],
                          "estimate_check": report_error(r["value"], tr, tol),
                          "raw_check": report_error(y[i], tr, tol) if y[i] is not None else None})
    extrap = local_interpolate(gt, gy, t[-1] + 5 * sc)
    reg = line_fit(t, cleaned)
    raw_pts = [i for i in range(n) if y[i] is not None]
    reg_raw = line_fit([t[i] for i in raw_pts], [y[i] for i in raw_pts])
    # --- root finding
    br = None
    for i in range(n - 1):
        if (cleaned[i] - th) * (cleaned[i + 1] - th) <= 0 and cleaned[i] != cleaned[i + 1]:
            br = (t[i], t[i + 1])
            break
    if br:
        g = lambda x: local_interpolate(t, cleaned, x)["value"] - th
        df = lambda x: central_difference(g, x, 1e-3 * sc)
        a, b, kind = br[0], br[1], "observed in measurements"
    else:
        g = lambda x: reg["slope"] * x + reg["intercept"] - th
        df = lambda x: reg["slope"]
        a, b, kind = t[-1], t[-1] + hz, "projected from linear trend (NOT observed)"
    roots = {"threshold": th, "kind": kind, "observed": bool(br), "bracket": [a, b],
             "bisection": _run(lambda: bisection(g, a, b, 1e-8 * sc)),
             "newton": _run(lambda: newton(g, df, (a + b) / 2, 1e-8 * sc))}
    # --- differentiation (step sizes are multiples of the typical time step)
    m = int(P["idx"]) if P.get("idx") is not None else n // 2
    m = min(max(m, 0), n - 1)
    f = lambda x: local_interpolate(t, cleaned, x)["value"]
    drows = []
    for h in (1.0 * sc, 2.0 * sc, 4.0 * sc):
        if t[m] - h >= t[0] and t[m] + h <= t[-1]:
            drows.append({"h": h, "forward": forward_difference(f, t[m], h), "backward": backward_difference(f, t[m], h),
                          "central": central_difference(f, t[m], h), "second": second_derivative(f, t[m], h)})
    dnote = "" if drows else "No step size fits around this index (too close to the start or end of the data); choose a more central index."
    demo = [{"h": h, "forward": forward_difference(math.sin, 1.0, h), "central": central_difference(math.sin, 1.0, h),
             "err_forward": abs(forward_difference(math.sin, 1.0, h) - math.cos(1.0)),
             "err_central": abs(central_difference(math.sin, 1.0, h) - math.cos(1.0))} for h in (1e-1, 1e-5, 1e-10)]
    # --- integration
    m2 = n if (n - 1) % 2 == 0 else n - 1
    cum, s = [0.0], 0.0
    for i in range(n - 1):
        s += trapz(t[i:i + 2], cleaned[i:i + 2])
        cum.append(s)
    spacing = _spacing(t)
    integ = {"trapezoid_all": trapz(t, cleaned), "used_points": m2,
             "trapezoid": trapz(t[:m2], cleaned[:m2]), "simpson": _run(lambda: simpson(t[:m2], cleaned[:m2])),
             "odd_rejected": _raises(lambda: simpson(t[:4], cleaned[:4])), "cumulative": cum, "spacing": spacing}
    if isinstance(integ["simpson"], float):
        integ["difference"] = abs(integ["simpson"] - integ["trapezoid"])
    # --- ODE demo: dy/dt = k (L - y); H is snapped to a multiple of the coarse step so both steps divide it
    tail = cleaned[-10:]
    vals_all = [v for v in cleaned]
    in_percent = min(vals_all) >= 0 and max(vals_all) <= 100
    bump = 10.0 if in_percent else (0.2 * (max(vals_all) - min(vals_all)) or 1.0)
    L = float(P["L"]) if P.get("L") is not None else sum(tail) / len(tail) + bump
    steps = (0.5 * sc, 0.1 * sc)
    H_used = max(round(H / steps[0]), 1) * steps[0]
    fo, ex = load_model(k, L)
    y0, ode = cleaned[-1], []
    for h in steps:
        tt, ye = euler_solve(fo, 0, y0, h, H_used)
        _, yr = rk4_solve(fo, 0, y0, h, H_used)
        yx = [ex(v, y0) for v in tt]
        ode.append({"h": h, "t": [t[-1] + v for v in tt], "euler": ye, "rk4": yr, "exact": yx,
                    "euler_max": max(abs(a - b) for a, b in zip(ye, yx)), "rk4_max": max(abs(a - b) for a, b in zip(yr, yx))})
    # --- ground-truth validation (only when the dataset has ground truth; never used by the algorithms)
    tri = [i for i in range(n) if truth[i] is not None]
    if tri:
        both = [i for i in tri if y[i] is not None]
        rm = lambda idx, arr: math.sqrt(sum((arr[i] - truth[i]) ** 2 for i in idx) / len(idx)) if idx else None
        acc = lambda idx, arr: sum(1 for i in idx if report_error(arr[i], truth[i], tol)["accepted"])
        tsum = {"available": True, "n": len(tri), "rmse_raw": rm(both, y), "rmse_cleaned": rm(tri, cleaned),
                "accepted_raw": acc(both, y), "n_raw": len(both), "accepted_cleaned": acc(tri, cleaned), "tolerance": tol}
    else:
        tsum = {"available": False}
    # --- decision
    cur, last = cleaned[-1], ode[1]["rk4"][-1]
    if br:
        status, msg = "CROSSED", f"Measurements cross {th:g} between t={br[0]:g} and t={br[1]:g} {unit}."
    elif isinstance(roots["bisection"], dict) and "root" in roots["bisection"]:
        status, msg = "PROJECTED", f"No measured crossing. The linear trend would reach {th:g} near t={roots['bisection']['root']:.2f} {unit}, an extrapolation."
    else:
        status, msg = "NOT REACHED", f"No crossing in the data and none within {hz:g} {unit} of the trend."
    return {"dataset": {"name": ds["name"], "column": ds["column"], "n": n, "time_unit": unit,
                        "source": ds.get("source", "")},
            "summary": {"total": n, "valid": len(good), "missing": len(miss), "anomalies": len(anom), "current": cur,
                        "current_estimated": (n - 1) in badset, "slope": reg["slope"], "cumulative": s,
                        "prediction": last, "status": status},
            "missing": miss, "anomaly_idx": anom, "cleaned": cleaned, "fills": fills, "fills_total": len(badset),
            "extrapolation": {"t": t[-1] + 5 * sc, **extrap}, "reg": reg, "reg_raw_slope": reg_raw["slope"],
            "roots": roots, "decision": {"status": status, "message": msg},
            "diff": {"index": m, "t": t[m], "rows": drows, "demo": demo, "note": dnote}, "integ": integ,
            "ode": {"k": k, "L": L, "y0": y0, "H": H, "H_used": H_used, "runs": ode},
            "truth": tsum, "params": {"tol": tol, "threshold": th, "horizon": hz, "k": k, "H": H, "idx": m},
            "validation": validation_suite()}


def _clean(o):
    """Make a result JSON-safe: non-finite floats become null (JSON has no NaN / Infinity)."""
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    return o


def _safe(fn):
    """JSON in / JSON out wrapper used by the browser. Never raises: errors come back as {"error": ...}."""
    def w(s):
        try:
            return json.dumps(_clean(fn(json.loads(s))))
        except (ValueError, KeyError, TypeError, ZeroDivisionError) as e:
            msg = str(e).strip("'") if isinstance(e, KeyError) else str(e)
            kind = "invalid" if isinstance(e, ValueError) else "internal"
            return json.dumps({"error": msg if kind == "invalid" else f"{type(e).__name__}: {e}", "kind": kind,
                               "detail": traceback.format_exc()})
        except Exception as e:  # unexpected: still return a readable message, keep the traceback for the console
            return json.dumps({"error": f"Unexpected error ({type(e).__name__}): {e}", "kind": "unexpected",
                               "detail": traceback.format_exc()})
    return w


def _evaluate(q):
    ds, rep = dataset_loader.evaluate(q["text"], q.get("name", "upload"), q.get("mapping"))
    return {"ok": ds is not None, "report": rep, "ds": ds if q.get("build") else None}


api_inspect = _safe(lambda q: dataset_loader.inspect_csv(q["text"], q.get("name", "upload")))
api_validate = _safe(_evaluate)
api_build = _safe(lambda q: _evaluate({**q, "build": True}))
api_parse = _safe(lambda q: parse_csv(q["text"], q.get("name", "upload"), q.get("mapping")))
api_generate = _safe(lambda q: generate(int(q.get("seed", 42)), int(q.get("n", 60))))
api_suggest = _safe(lambda q: suggest_params(q["ds"]))
api_analyze = _safe(lambda q: analyze(q["ds"], q.get("p", {})))
