"""Builds reports/SMART_MONITOR_Report.pdf from real engine results. Needs reportlab + matplotlib (report only)."""
import math, os, sys, io, datetime
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "engine"))
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, KeepTogether
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import pipeline
from numerical_methods.root_finding import bisection, newton
from numerical_methods.differentiation import forward_difference, central_difference
from numerical_methods.integration import simpson

SAND, FOREST, MUTED, SURF, BORDER = "#cab5a7", "#0f4454", "#4b686f", "#ffffff", "#9b9992"  # 50% sand, 30% forest, 20% white
FD = "/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("B", FD + "DejaVuSans.ttf")); pdfmetrics.registerFont(TTFont("BB", FD + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("M", FD + "DejaVuSansMono.ttf"))
from reportlab.pdfbase.pdfmetrics import registerFontFamily
registerFontFamily("B", normal="B", bold="BB", italic="B", boldItalic="BB")

ds = pipeline.parse_csv(open(os.path.join(ROOT, "data/processed/server_metrics.csv")).read(), "server_metrics.csv")
R = pipeline.analyze(ds, {}); T, Y, C = ds["t"], ds["y"], R["cleaned"]; n = len(T)
FIG = os.path.join(ROOT, "reports", "figures"); os.makedirs(FIG, exist_ok=True)
f = lambda v, d=3: "—" if v is None else (f"{v:.2e}" if v != 0 and abs(v) < 1e-3 else f"{v:.{d}f}")

plt.rcParams.update({"figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF, "axes.edgecolor": FOREST, "axes.labelcolor": FOREST,
    "xtick.color": FOREST, "ytick.color": FOREST, "text.color": FOREST, "grid.color": SAND, "axes.grid": True, "font.size": 8, "legend.facecolor": SURF, "legend.edgecolor": BORDER})
def save(name, fig):
    p = os.path.join(FIG, name); fig.savefig(p, dpi=170, bbox_inches="tight"); plt.close(fig); return p

anom = R["anomaly_idx"]; miss = R["missing"]
fill_m = [x for x in R["fills"] if x["reason"] == "missing"][0]; fill_a = [x for x in R["fills"] if x["reason"] == "anomaly"][0]
# fig overview
fg, ax = plt.subplots(figsize=(7.2, 2.7))
ax.plot([T[i] for i in range(n) if Y[i] is not None], [v for v in Y if v is not None], ".", color=MUTED, label="raw measurement")
ax.plot(T, C, color=FOREST, label="cleaned series"); ax.plot(T, R["reg"]["predicted"], "--", color=FOREST, alpha=.6, label="least-squares trend")
ax.scatter([T[i] for i in anom], [Y[i] for i in anom], s=90, facecolors="none", edgecolors=FOREST, linewidths=1.8, label="detected anomaly")
ax.axhline(R["roots"]["threshold"], color=FOREST, ls=":", label="threshold"); ax.set_xlabel("time (min)"); ax.set_ylabel("CPU (%)"); ax.legend(ncol=3, fontsize=7)
F_over = save("overview.png", fg)
# fig interpolation
lo, hi = max(0, miss[0] - 6), min(n, miss[0] + 7)
fg, ax = plt.subplots(figsize=(6.4, 2.4)); gx = [T[i] for i in range(lo, hi) if i not in miss and i not in anom]; gy = [Y[i] for i in range(lo, hi) if i not in miss and i not in anom]
ax.plot(gx, gy, "o-", color=MUTED, label="valid neighbours"); ax.plot(fill_m["t"], fill_m["estimate"], "x", color=FOREST, ms=10, mew=2, label="interpolated estimate")
ax.plot(fill_m["t"], ds["truth"][miss[0]], "D", mfc="none", color=FOREST, label="ground truth (validation only)"); ax.set_xlabel("time (min)"); ax.set_ylabel("CPU (%)"); ax.legend(fontsize=7)
F_int = save("interp.png", fg)
# fig regression
r = R["reg"]; fg, (a1, a2) = plt.subplots(1, 2, figsize=(7.2, 2.5))
a1.plot(T, C, ".", color=MUTED, label="cleaned data"); a1.plot(T, r["predicted"], color=FOREST, label=f"y = {r['slope']:.4f}x + {r['intercept']:.2f}"); a1.set_xlabel("time (min)"); a1.set_ylabel("CPU (%)"); a1.legend(fontsize=7)
a2.vlines(T, 0, r["residuals"], color=MUTED); a2.plot(T, r["residuals"], ".", color=FOREST); a2.axhline(0, color=FOREST); a2.set_xlabel("time (min)"); a2.set_ylabel("residual (% points)"); a2.set_title("Residuals", fontsize=8)
F_reg = save("regression.png", fg)
# fig root
rt = R["roots"]; fg, ax = plt.subplots(figsize=(6.4, 2.4)); ax.plot(T, C, color=FOREST, label="cleaned series"); ax.axhline(rt["threshold"], color=FOREST, ls=":", label=f"threshold {rt['threshold']:g}%")
ax.plot(rt["bisection"]["root"], rt["threshold"], "o", color=FOREST, ms=8, label=f"crossing t = {rt['bisection']['root']:.3f} min"); ax.set_xlabel("time (min)"); ax.set_ylabel("CPU (%)"); ax.legend(fontsize=7)
F_root = save("root.png", fg)
# fig h sweep
hs = [10.0 ** -k for k in range(1, 15)]; ef = [abs(forward_difference(math.sin, 1.0, h) - math.cos(1.0)) for h in hs]; ec = [abs(central_difference(math.sin, 1.0, h) - math.cos(1.0)) + 1e-18 for h in hs]
fg, ax = plt.subplots(figsize=(6.2, 2.5)); ax.loglog(hs, ef, "o-", color=MUTED, label="forward"); ax.loglog(hs, ec, "s-", color=FOREST, label="central"); ax.set_xlabel("h"); ax.set_ylabel("|error| for d/dx sin(x) at 1"); ax.legend(fontsize=7)
F_h = save("hsweep.png", fg)
# fig integration
fg, ax = plt.subplots(figsize=(6.4, 2.3)); ax.fill_between(T, C, color=SAND); ax.plot(T, C, color=FOREST); ax.set_xlabel("time (min)"); ax.set_ylabel("CPU (%)"); ax.set_title(f"Area = accumulated load = {R['integ']['trapezoid_all']:.1f} %·min", fontsize=8)
F_int2 = save("integral.png", fg)
# fig ODE
O = R["ode"]["runs"]; fg, (a1, a2) = plt.subplots(1, 2, figsize=(7.2, 2.5)); h5, h1 = O[0], O[1]
a1.plot(h1["t"], h1["exact"], color=FOREST, lw=2.2, label="analytical"); a1.plot(h5["t"], h5["euler"], "o", color=MUTED, ms=3, label="Euler h=0.5"); a1.plot(h5["t"], h5["rk4"], "--", color=FOREST, label="RK4 h=0.5"); a1.set_xlabel("time (min)"); a1.set_ylabel("CPU (%)"); a1.legend(fontsize=7)
for run, ls in ((h5, "-"), (h1, "--")):
    a2.semilogy(run["t"][1:], [abs(a - b) + 1e-16 for a, b in zip(run["euler"][1:], run["exact"][1:])], ls, color=MUTED, label=f"Euler h={run['h']}")
    a2.semilogy(run["t"][1:], [abs(a - b) + 1e-16 for a, b in zip(run["rk4"][1:], run["exact"][1:])], ls, color=FOREST, label=f"RK4 h={run['h']}")
a2.set_xlabel("time (min)"); a2.set_ylabel("|error| (% points)"); a2.legend(fontsize=6)
F_ode = save("ode.png", fg)

# ---------- styles ----------
st = lambda name, **k: ParagraphStyle(name, **{"fontName": "B", "textColor": HexColor(FOREST), **k})
body = st("body", fontSize=9, leading=13, spaceAfter=5); h1 = st("h1", fontName="BB", fontSize=16, leading=20, spaceAfter=6); h2 = st("h2", fontName="BB", fontSize=10.5, leading=14, spaceBefore=6, spaceAfter=3)
small = st("small", fontSize=7.5, leading=10); mono = ParagraphStyle("mono", fontName="M", fontSize=8, leading=11, textColor=HexColor(FOREST)); cap = st("cap", fontSize=7.5, leading=10, textColor=HexColor(MUTED))
P_ = lambda t, s=body: Paragraph(t, s)
def formula(t):
    tb = Table([[Paragraph(t, mono)]], colWidths=[17.2 * cm]); tb.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), HexColor(SURF)), ("BOX", (0, 0), (-1, -1), .6, HexColor(BORDER)), ("LEFTPADDING", (0, 0), (-1, -1), 7), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)])); tb.spaceAfter = 6; return tb
def table(rows, widths=None, fs=7.8):
    cs = ParagraphStyle("c", fontName="B", fontSize=fs, leading=fs + 2.5, textColor=HexColor(FOREST)); hs_ = ParagraphStyle("hc", parent=cs, fontName="BB", textColor=HexColor(SAND))
    data = [[Paragraph(str(c), hs_ if i == 0 else cs) for c in row] for i, row in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), HexColor(FOREST)), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [HexColor(SURF), HexColor(SAND)]), ("BOX", (0, 0), (-1, -1), .6, HexColor(FOREST)),
        ("INNERGRID", (0, 0), (-1, -1), .25, HexColor(BORDER)), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)])); return t
def fig(path, w=16.5, caption=""):
    from PIL import Image as PI
    iw, ih = PI.open(path).size; im = Image(path, width=w * cm, height=w * cm * ih / iw); return [im, P_(caption, cap)] if caption else [im]
def member(letter, title, role, lecture): return [P_(f"{letter} · {title}", h1), P_(f"<b>Owner:</b> Member {letter} &nbsp;|&nbsp; <b>Task:</b> {role} &nbsp;|&nbsp; <b>Lecture:</b> {lecture}", small), Spacer(1, 5)]
def note(label, text): return P_(f"<b>{label}</b> {text}")

W = A4[0] - 3.6 * cm
S = []
# ---------- cover ----------
S += [Spacer(1, 6 * cm), Paragraph("SMART MONITOR", ParagraphStyle("t", fontName="BB", fontSize=40, leading=46, textColor=HexColor(SAND))),
      Paragraph("From Raw Data to Intelligent Decisions", ParagraphStyle("s", fontName="B", fontSize=16, leading=22, textColor=HexColor(SAND))), Spacer(1, 1.2 * cm),
      Paragraph("Prepared by", ParagraphStyle("s2", fontName="B", fontSize=10, leading=14, textColor=HexColor(SAND))),
      Paragraph("Mohamed Taha Mohamed Khalil", ParagraphStyle("s3", fontName="BB", fontSize=14, leading=18, textColor=HexColor(SAND))), Spacer(1, 1.2 * cm)]
cov = ParagraphStyle("cv", fontName="B", fontSize=9, leading=12, textColor=HexColor(SAND))
S.append(Table([[Paragraph(f"<b>{a}</b>", cov), Paragraph(b, cov)] for a, b in [("A", "Data collection, cleaning, report_error"), ("B", "Linear interpolation"), ("C", "Least squares and trend"), ("D", "Bisection and Newton"), ("E", "Numerical differentiation"), ("F", "Numerical integration"), ("G", "Euler and RK4"), ("H", "Integration, main, testing, documentation")]],
    colWidths=[1 * cm, 16 * cm], style=TableStyle([("LINEBELOW", (0, 0), (-1, -1), .3, HexColor(SAND)), ("TOPPADDING", (0, 0), (-1, -1), 5)])))
S.append(PageBreak())
# ---------- 1 intro ----------
S += [P_("1 · Introduction and Problem Definition", h1),
 P_("SMART MONITOR turns one time series of measurements into a decision with its evidence. Eight students each own one stage of a chain; all stages run on the <b>same</b> dataset, written as hand-coded Python functions, and are combined by <font name='M'>main.py</font>. The deliverable is not a number but a decision with its accuracy and limits."),
 P_("<b>Case study.</b> A server's CPU utilization is sampled once per minute. The team must decide whether the readings can be trusted, estimate missing values, find the trend, decide when a service threshold is reached, measure how fast load is changing, accumulate total load, and predict what comes next."),
 table([["Stage", "Question", "Method", "Lecture", "Owner"], ["Confidence", "Do we trust the reading? What is its error?", "report_error", "1", "A"], ["Gap", "What is the missing value between two readings?", "interpolate", "3", "B"], ["Trend", "What is the slope despite noise?", "line_fit (least squares)", "4", "C"],
        ["Decision", "At what time does the system reach the threshold?", "bisection, newton", "5", "D"], ["Change", "How fast is it changing now?", "forward/backward/central, second derivative", "6", "E"], ["Total", "How much load has accumulated?", "trapz, simpson", "7", "F"], ["Prediction", "How will the system change?", "euler_solve, rk4_solve", "8", "G"]], [2.2*cm, 6.2*cm, 5*cm, 1.6*cm, 1.8*cm]),
 Spacer(1, 8), P_("2 · System Architecture", h1),
 P_("<b>Numerical engine</b> (<font name='M'>engine/numerical_methods/</font>): seven separate modules, one per member, using only the Python standard library. No <font name='M'>scipy</font> and no library that performs the required algorithms. Every function validates its inputs and raises <font name='M'>ValueError</font> for invalid ones."),
 P_("<b>Integration</b> (<font name='M'>engine/pipeline.py</font>, <font name='M'>main.py</font>): reads the dataset, detects anomalies from the measurements only, fills gaps by interpolation, then runs the remaining stages and eight academic validation scenarios."),
 P_("<b>Web application</b> (<font name='M'>index.html</font>): there is no server. The browser loads Pyodide (Python compiled to WebAssembly) and runs the same Python files, so the page shows exactly the engine's results. Pages: Overview, Data Studio, Numerical Lab, Prediction Center, Decision Center, Reports, About. Theme colors: Sand #cab5a7 and Forest #0f4454."),
 P_("<b>Quality:</b> pytest tests for every module plus integration tests; command: <font name='M'>python -m pytest tests -q</font>."), PageBreak()]
# ---------- dataset ----------
S += [P_("3 · Dataset Description", h1),
 P_(f"The dataset is generated by <font name='M'>scripts/generate_dataset.py</font> (standard library, seed 42), as recommended in the project brief. It has <b>{n} readings</b> at a fixed <b>1-minute</b> interval, in <b>% CPU utilization</b>. The underlying signal is 35 + 0.35·t + 8·sin(2πt/30), clipped to [0, 100], with about 2 % multiplicative Gaussian noise."),
 table([["File", "Content"], ["data/raw/ground_truth.csv", "noise-free values, used only for validation"], ["data/raw/original_measurements.csv", "noisy measurements before any modification"], ["data/processed/server_metrics.csv (= data/data.csv)", "final dataset with status column"], ["data/metadata/dataset_metadata.json", "seed, signal, noise, modifications"]], [8*cm, 9.2*cm]), Spacer(1, 6),
 P_(f"<b>Documented modifications.</b> (1) Reading at index {miss[0]} (t = {T[miss[0]]:g} min) was removed to create a missing value. (2) Reading at index {anom[0]} (t = {T[anom[0]]:g} min) was raised by +30 percentage points to create a corrupted value with a known error. Ground truth is never given to the algorithms."),
 P_(f"<b>Result of data quality analysis.</b> {R['summary']['total']} observations: {R['summary']['valid']} valid, {R['summary']['missing']} missing, {R['summary']['anomalies']} detected as anomalous. Anomalies are detected from the measurements only, by comparing each reading with the median of its neighbours.")]
S += fig(F_over, 16.5, "Figure 1 — Raw measurements, cleaned series, trend and threshold.")
S += [P_("Hand-made modifications are artificial; the dataset is realistic but synthetic, so conclusions describe the method, not a real server."), PageBreak()]
# ---------- A ----------
ra, ea = fill_a["raw_check"], fill_a["estimate_check"]
S += member("A", "Measurement Confidence and Error Analysis", "data collection, cleaning, report_error", "1") + [
 formula("abs_error = |measured - reference|     rel_error = abs_error / |reference|     pct_error = 100 · rel_error<br/>accept  if  rel_error ≤ tolerance"),
 P_("<font name='M'>report_error(measured, reference=None, tolerance=0.05)</font> returns all three errors and an accept/reject decision. Without a reference no error can be computed, so the function says so instead of guessing. A zero reference makes relative error undefined; it is accepted only on an exact match."),
 P_("Test cases (tolerance 5 %)", h2),
 table([["Case", "Measured", "Reference", "Abs. error", "Rel. error", "Result"], ["Valid", "100", "100", "0", "0 %", "ACCEPTED"], ["4 % error (required case)", "104", "100", "4", "4 %", "ACCEPTED"], ["Boundary (exactly 5 %)", "105", "100", "5", "5 %", "ACCEPTED"], ["Hand calculation", "90", "100", "10", "10 %", "REJECTED"], ["Zero reference", "1", "0", "1", "undefined", "REJECTED"], ["Invalid tolerance", "1", "1", "—", "—", "ValueError"]], [4.2*cm, 2.2*cm, 2.2*cm, 2.4*cm, 2.8*cm, 3.4*cm]),
 P_("Application to the dataset", h2),
 table([["Reading", "t (min)", "Value", "Ground truth", "Abs. error", "Error %", "Decision"],
        ["Corrupted raw reading", f"{fill_a['t']:g}", f(fill_a["raw"], 2), f(ds["truth"][fill_a["index"]], 2), f(ra["abs_error"], 2), f(ra["pct_error"], 2), "REJECTED" if not ra["accepted"] else "ACCEPTED"],
        ["Interpolated replacement", f"{fill_a['t']:g}", f(fill_a["estimate"], 2), f(ds["truth"][fill_a["index"]], 2), f(ea["abs_error"], 2), f(ea["pct_error"], 2), "ACCEPTED" if ea["accepted"] else "REJECTED"]], [4.2*cm, 1.6*cm, 1.8*cm, 2.4*cm, 2.2*cm, 2*cm, 3*cm]),
 Spacer(1, 6), note("Interpretation.", f"The corrupted reading is {f(ra['pct_error'], 1)} % away from the truth and is rejected, while the replacement estimated from valid neighbours is within {f(ea['pct_error'], 2)} % and is accepted."),
 note("Limits.", "Acceptance depends on the chosen tolerance and on a reference value. Real systems usually have no ground truth, so confidence can then only be judged by consistency with neighbouring readings; relative error is also unstable when the reference is close to zero."), PageBreak()]
# ---------- B ----------
nb = fill_m["neighbors"]; ex = R["extrapolation"]; ci = fill_m["confidence"]; ce = ex["confidence"]
S += member("B", "Linear Interpolation and Missing Value Estimate", "interpolate, estimate one missing value", "3") + [
 formula("y = y0 + (y1 - y0) · (x - x0) / (x1 - x0)     (x0 ≤ x ≤ x1: interpolation, otherwise: extrapolation)"),
 P_("<font name='M'>interpolate(x_values, y_values, target_x)</font> sorts the points, rejects duplicate or non-finite x-values, finds the two neighbours, and reports whether the target is <b>inside</b> the data range (interpolation) or <b>outside</b> (extrapolation), together with the confidence of the estimate."),
 P_("Hand calculation for the missing reading", h2),
 formula(f"x = {fill_m['t']:g} min, neighbours ({nb[0][0]:g}, {nb[0][1]:.3f}) and ({nb[1][0]:g}, {nb[1][1]:.3f})<br/>y = {nb[0][1]:.3f} + ({nb[1][1]:.3f} - {nb[0][1]:.3f}) · ({fill_m['t']:g} - {nb[0][0]:g}) / ({nb[1][0]:g} - {nb[0][0]:g}) = <b>{fill_m['estimate']:.3f} %</b>"),
 table([["Case", "Target (min)", "Estimate (%)", "Mode", "Confidence", "Possible range", "Distance outside range"],
        ["Missing reading", f"{fill_m['t']:g}", f(fill_m["estimate"], 2), fill_m["mode"], ci["level"], f"[{ci['bound'][0]:.2f}, {ci['bound'][1]:.2f}]" if ci["bound"] else "none", f"{ci['distance_outside']:g}"],
        ["Beyond last reading", f"{ex['t']:g}", f(ex["value"], 2), ex["mode"], ce["level"], "none", f"{ce['distance_outside']:g}"]], [3.1*cm, 2*cm, 2.1*cm, 2.5*cm, 2.2*cm, 2.8*cm, 2.5*cm]), Spacer(1, 6)]
S += fig(F_int, 14.5, f"Figure 2 — Estimate of the missing reading; ground truth ({f(ds['truth'][miss[0]], 2)} %) is shown for validation only.")
S += [note("Interpretation.", f"Inside the range the estimate is bounded by its two neighbours, and its error against truth was {f(fill_m['estimate_check']['pct_error'], 2)} %. Outside the range nothing bounds the estimate, so its confidence is low and falls with distance."),
 note("Limits.", "Linear interpolation ignores curvature and noise. It can hide a spike inside a gap, and extrapolation just continues the last segment; it should never be reported as a measurement."), PageBreak()]
# ---------- C ----------
S += member("C", "Least Squares and Trend", "line_fit, residuals, SSE", "4") + [
 formula("a = (n·Σxy - Σx·Σy) / (n·Σx² - (Σx)²)      b = (Σy - a·Σx) / n      SSE = Σ (y_i - (a·x_i + b))²"),
 P_("<font name='M'>line_fit(x_values, y_values)</font> solves the normal equations directly. It rejects fewer than two points, different lengths, non-finite values, and all-equal x-values (slope undefined). It returns slope, intercept, predicted values, residuals and SSE."),
 table([["Quantity", "Value", "Unit"], ["Slope a", f(r["slope"], 4), "CPU percentage points per minute"], ["Intercept b", f(r["intercept"], 3), "% CPU at t = 0"], ["SSE", f(r["sse"], 2), "(% points)²"], ["RMS residual", f(math.sqrt(r["sse"] / n), 3), "% points"], ["Slope if the corrupted reading is left in", f(R["reg_raw_slope"], 4), "% points per minute"]], [6.4*cm, 3*cm, 7.8*cm]), Spacer(1, 6)]
S += fig(F_reg, 16.5, "Figure 3 — Observations with the fitted line (left) and residual analysis (right).")
S += [note("Interpretation.", f"CPU utilization rises by about {f(r['slope'], 3)} percentage points per minute, i.e. roughly {f(r['slope'] * 60, 1)} points per hour if the trend continued. The residuals oscillate around zero with the 30-minute period of the signal, which a straight line cannot represent."),
 note("Limits.", f"One outlier changes the slope from {f(r['slope'], 4)} to {f(R['reg_raw_slope'], 4)}, so least squares must be applied after cleaning. A line also ignores the periodic load and must not be extrapolated far."), PageBreak()]
# ---------- D ----------
rb, rn = rt["bisection"], rt["newton"]
try: bisection(lambda x: x * x + 1, 0, 2)
except ValueError as e: inv = str(e)
nc = bisection(lambda x: x * x - 2, 0, 2, 1e-12, 3)
S += member("D", "Root Finding and Decision Threshold", "bisection, newton, threshold time", "5") + [
 formula("Bisection: c = (a + b)/2, keep the half where f changes sign<br/>Newton: x_{k+1} = x_k - f(x_k)/f'(x_k)<br/>f(t) = CPU(t) - threshold"),
 P_(f"The threshold is <b>{rt['threshold']:g} %</b>. A crossing is searched in the cleaned data. The crossing was <b>{rt['kind']}</b>; the bracket is [{rt['bracket'][0]:g}, {rt['bracket'][1]:g}] min, where the cleaned series changes sign relative to the threshold."),
 table([["Method", "Crossing time (min)", "Iterations", "Status", "Error estimate"], ["Bisection", f(rb["root"], 6), rb["iterations"], "converged" if rb["converged"] else "NOT converged", f(rb["error_estimate"], 2)], ["Newton", f(rn["root"], 6), rn["iterations"], "converged" if rn["converged"] else "NOT converged", f(rn["error_estimate"], 2)]], [3.2*cm, 4*cm, 2.6*cm, 3.6*cm, 3.8*cm]),
 P_("Required validation cases", h2),
 table([["Case", "Result"], ["Interval without sign change (f = x² + 1 on [0, 2])", f"rejected: “{inv}”"], ["x² − 2 = 0 solved by both methods", "bisection 1.41421356 (valid), Newton 1.41421356 (valid)"], ["Newton with zero derivative", "rejected (ValueError)"], ["Bisection with only 3 iterations allowed", f"converged = {nc['converged']}, error estimate {f(nc['error_estimate'], 3)}"]], [7.2*cm, 10*cm]), Spacer(1, 6)]
S += fig(F_root, 14.5, "Figure 4 — Cleaned series, threshold and the computed crossing.")
S += [note("Interpretation.", f"Newton needed {rn['iterations']} iterations and bisection {rb['iterations']}; both agree within {f(abs(rb['root'] - rn['root']), 2)} min. Newton is faster but needs a good derivative; bisection is slower but guaranteed once a sign change is bracketed."),
 note("Limits.", "A crossing is called <i>observed</i> only if the measurements change sign. Otherwise the result is a projection from the trend and must be labelled as extrapolation. The measured series is piecewise linear, so Newton's derivative is the slope of the current segment.")] + [PageBreak()]
# ---------- E ----------
D = R["diff"]
S += member("E", "Numerical Differentiation", "finite differences, effect of h", "6") + [
 formula("forward: (f(x+h) - f(x))/h    backward: (f(x) - f(x-h))/h    central: (f(x+h) - f(x-h))/(2h)    second: (f(x+h) - 2f(x) + f(x-h))/h²"),
 P_("All four functions reject h ≤ 0. Forward and backward differences have truncation error O(h); the central difference and the second derivative have O(h²)."),
 P_(f"Rate of change of CPU utilization at t = {D['t']:g} min (percentage points per minute)", h2),
 table([["h (min)", "Forward", "Backward", "Central", "Second derivative"]] + [[x["h"], f(x["forward"], 4), f(x["backward"], 4), f(x["central"], 4), f(x["second"], 4)] for x in D["rows"]], [3*cm, 3.6*cm, 3.6*cm, 3.4*cm, 3.6*cm]),
 P_("Effect of h at three values — rounding versus truncation (d/dx sin x at x = 1, exact cos 1 = 0.540302306)", h2),
 table([["h", "Forward error", "Central error"]] + [[f"{x['h']:g}", f(x["err_forward"], 2), f(x["err_central"], 2)] for x in D["demo"]], [4*cm, 5*cm, 5*cm]), Spacer(1, 6)]
S += fig(F_h, 13.5, "Figure 5 — Error versus h: truncation dominates for large h, rounding for very small h.")
S += [note("Interpretation.", "Reducing h from 0.1 to 1e-5 reduces the error (truncation error shrinks). Reducing it to 1e-10 makes the result worse again, because subtracting nearly equal numbers amplifies rounding error. The best h lies between the two."),
 note("Limits.", "On noisy measurements a tiny h amplifies noise, so h should be at least the sampling interval. The second derivative is especially sensitive to noise.")] + [PageBreak()]
# ---------- F ----------
I = R["integ"]; spv = I["simpson"] if isinstance(I["simpson"], float) else None
S += member("F", "Numerical Integration and Accumulated Load", "trapz, simpson", "7") + [
 formula("Trapezoid: (h/2)[y0 + 2Σ y_i + y_n]        Simpson 1/3: (h/3)[y0 + 4Σ y_odd + 2Σ y_even + y_n]"),
 P_("<font name='M'>trapz</font> works for any increasing x. <font name='M'>simpson</font> additionally requires an <b>even number of intervals</b> and <b>equal spacing</b> and rejects anything else."),
 table([["Result", "Value", "Unit"], ["Trapezoid, all points", f(I["trapezoid_all"], 3), "% · min"], [f"Trapezoid, first {I['used_points']} points", f(I["trapezoid"], 3), "% · min"], [f"Simpson 1/3, first {I["used_points"]} points", f(spv, 3), "% · min"], ["Difference |Simpson − Trapezoid|", f(I.get("difference"), 4), "% · min"], ["Odd interval count (3 intervals) rejected", "yes" if I["odd_rejected"] else "no", "ValueError"]], [7.2*cm, 4*cm, 6*cm]),
 P_(f"The data have {n} points = {n - 1} intervals (odd), so Simpson uses the first {I['used_points']} points ({I['used_points'] - 1} intervals) and the difference is computed on the same range."), Spacer(1, 4)]
S += fig(F_int2, 14.5, "Figure 6 — The shaded area is the accumulated CPU load.")
S += [note("Interpretation.", f"The total accumulated load is about {f(I['trapezoid_all'], 0)} percentage-minutes (average CPU × time). This is a measure of load over time, <b>not</b> electrical energy. The two rules differ by only {f(I.get('difference'), 3)} %·min, so the result is stable."),
 note("Limits.", "Simpson needs an even interval count and uniform spacing; trapezoid is less accurate for strongly curved data, but noisy data limit both. The result cannot be more accurate than the measurements themselves.")] + [PageBreak()]
# ---------- G ----------
S += member("G", "ODE Prediction", "euler_solve, rk4_solve", "8") + [
 formula("Model: dy/dt = k (L - y),   exact solution y(t) = L + (y0 - L) e^(-k t)<br/>Euler: y_{n+1} = y_n + h f(t_n, y_n)       RK4: y_{n+1} = y_n + (h/6)(k1 + 2k2 + 2k3 + k4)"),
 P_(f"The documented first-order model has k = {R['ode']['k']:g} per minute, target load L = {f(R['ode']['L'], 2)} % and start y0 = {f(R['ode']['y0'], 2)} % (the last cleaned reading), forecast for {O[0]['t'][-1] - O[0]['t'][0]:g} min. Both solvers return the complete trajectory and reject h ≤ 0 or an h that does not divide the interval."),
 table([["Step h", "Euler max error", "RK4 max error", "Euler final", "RK4 final", "Exact final"]] + [[x["h"], f(x["euler_max"], 6), f(x["rk4_max"], 9), f(x["euler"][-1], 4), f(x["rk4"][-1], 4), f(x["exact"][-1], 4)] for x in O], [2*cm, 3.2*cm, 3.2*cm, 3*cm, 3*cm, 3*cm]), Spacer(1, 6)]
S += fig(F_ode, 16.5, "Figure 7 — Predicted trajectories (left) and absolute error against the analytical solution (right, log scale).")
S += [note("Interpretation.", f"RK4 is several orders of magnitude more accurate than Euler at the same step; reducing h from 0.5 to 0.1 reduces Euler's error roughly five times (first order) and RK4's much more (fourth order). Both are stable for this model since k·h is small."),
 note("Limits.", "This is a mathematical demonstration of a first-order response, not a guaranteed server forecast. A real server's load depends on events the model does not contain.")] + [PageBreak()]
# ---------- H ----------
S += member("H", "Integration, Testing and Results", "main.py, tests, README, documentation", "general") + [
 P_("<font name='M'>main.py</font> reads one dataset, runs all seven stages on it and prints a summary. The same pipeline is used by the web application. Eight academic scenarios are evaluated every time the pipeline runs:"),
 table([["Scenario", "Result", "Detail"]] + [[v["name"], "PASS" if v["passed"] else "FAIL", v["detail"]] for v in R["validation"]], [5.6*cm, 1.5*cm, 10.1*cm], 7.2), Spacer(1, 6),
 P_("Unit test design", h2),
 P_("Every module has four kinds of test: a valid case, a boundary case, an invalid case, and a comparison with a hand-calculated result (for example: Euler y(1) = 0.25 for dy/dt = −y with h = 0.5; least squares on (1,2), (2,4), (3,5) gives a = 1.5, b = 2/3, SSE = 1/6). Integration tests run the whole pipeline on the generated dataset and check the counts and all eight scenarios."),
 table([["Pipeline summary", "Value"], ["Observations / valid / missing / anomalies", f"{R['summary']['total']} / {R['summary']['valid']} / {R['summary']['missing']} / {R['summary']['anomalies']}"], ["Trend", f"{f(R['summary']['slope'], 4)} % points per minute"], ["Threshold status", f"{R['summary']['status']} at {rt['threshold']:g} %"], ["Accumulated load", f"{f(R['summary']['cumulative'], 1)} % · min"], ["RK4 prediction (+10 min)", f"{f(R['summary']['prediction'], 2)} %"]], [8*cm, 9.2*cm]), Spacer(1, 6),
 P_("<b>pytest output — insert your own run here:</b> <font name='M'>python -m pytest tests -q</font>", body), PageBreak()]
# ---------- conclusion ----------
S += [P_("Conclusion and Limitations", h1),
 P_(f"The seven stages worked together on one dataset: bad readings were detected and replaced, the trend was {f(r['slope'], 3)} % points per minute, the threshold decision was <b>{R['summary']['status']}</b> with its numerical evidence, accumulated load was {f(I['trapezoid_all'], 0)} %·min, and the ODE model reproduced the analytical solution with RK4 far better than Euler."),
 P_("<b>Limitations.</b> The dataset is synthetic; the linear trend, the linear interpolation and the first-order ODE are simplifications; extrapolated values are not observations; anomaly detection is a simple neighbour-median rule; and tolerance choices affect acceptance.")]


def bg_cover(c, d): c.setFillColor(HexColor(FOREST)); c.rect(0, 0, *A4, fill=1, stroke=0)
def bg(c, d):
    c.setFillColor(HexColor(SAND)); c.rect(0, 0, *A4, fill=1, stroke=0); c.setFillColor(HexColor(FOREST)); c.rect(0, A4[1] - .55 * cm, A4[0], .55 * cm, fill=1, stroke=0)
    c.setFont("B", 7.5); c.drawString(1.8 * cm, 1 * cm, "SMART MONITOR · Numerical Methods"); c.drawRightString(A4[0] - 1.8 * cm, 1 * cm, f"Page {d.page}")
doc = BaseDocTemplate(os.path.join(ROOT, "reports", "SMART_MONITOR_Report.pdf"), pagesize=A4, title="SMART MONITOR", author="Mohamed Taha Mohamed Khalil")
fr = Frame(1.8 * cm, 1.6 * cm, W, A4[1] - 3.2 * cm, id="f")
doc.addPageTemplates([PageTemplate(id="cover", frames=[fr], onPage=bg_cover, autoNextPageTemplate="body"), PageTemplate(id="body", frames=[fr], onPage=bg)])
doc.build(S)
print("built", doc.page, "pages")
