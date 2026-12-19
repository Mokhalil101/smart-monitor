<div align="center">

<img src="docs/banner.svg" alt="SMART MONITOR - From Raw Data to Intelligent Decisions" width="100%">

<br>

[![Live demo](https://img.shields.io/badge/%E2%96%B6%20LIVE%20DEMO-open%20the%20app-f47230?style=for-the-badge)](https://mokhalil101.github.io/smart-monitor/)
[![Try the sample data](https://img.shields.io/badge/TRY%20IT-server__cpu__usage.csv-00b894?style=for-the-badge)](data/samples/server_cpu_usage.csv)
[![Quick start](https://img.shields.io/badge/QUICK%20START-60%20seconds-257de0?style=for-the-badge)](#try-it)

![Python](https://img.shields.io/badge/Python-3.10%2B-0f4454?logo=python&logoColor=white)
![Pyodide](https://img.shields.io/badge/Pyodide-0.26.4-cab5a7?labelColor=0f4454)
![No backend](https://img.shields.io/badge/backend-none-00b894)
![Dependencies](https://img.shields.io/badge/runtime%20deps-stdlib%20only-6a4ce2)
![Unit tests](https://img.shields.io/badge/pytest-43%20passed-008a17)
![Browser tests](https://img.shields.io/badge/browser%20checks-82%2F82-257de0)

**Upload a time-series CSV and watch it pass through seven hand-written numerical methods,**<br>
**running as real Python inside your browser. No server. No numpy. No scipy.**

</div>

<p align="center">
<a href="#try-it">Try it</a> ·
<a href="#what-it-does">What it does</a> ·
<a href="#dashboard">Dashboard</a> ·
<a href="#your-data">Your data</a> ·
<a href="#run-locally">Run locally</a> ·
<a href="#troubleshooting">Troubleshooting</a> ·
<a href="#architecture">Architecture</a> ·
<a href="#command-line">CLI</a> ·
<a href="#testing">Testing</a> ·
<a href="#limitations">Limitations</a> ·
<a href="#license">License</a>
</p>

---

<a id="try-it"></a>

## 🚀 Try it in 60 seconds with `server_cpu_usage.csv`

The repository ships a ready-made dataset: **[`data/samples/server_cpu_usage.csv`](data/samples/server_cpu_usage.csv)** (8 hours of server CPU usage, one reading every 2 minutes). Use it to see the whole workflow without preparing any data.

<table>
<tr>
<td width="34"><b>1️⃣</b></td>
<td><b>Start the app</b><br>
Windows: double-click <code>run.bat</code> &nbsp;·&nbsp; macOS/Linux: <code>./run.sh</code> &nbsp;·&nbsp; or <code>python -m http.server 8000</code> and open <a href="http://localhost:8000">http://localhost:8000</a></td>
</tr>
<tr>
<td><b>2️⃣</b></td>
<td><b>Open <kbd>Data Studio</kbd></b> in the left menu</td>
</tr>
<tr>
<td><b>3️⃣</b></td>
<td><b>Load the file</b>, either way:<br>
• click <kbd>Upload file…</kbd> and pick <code>data/samples/server_cpu_usage.csv</code> from the project folder, <i>or drag the file onto the page</i><br>
• or choose <b>"Server CPU, 8 hours"</b> in the <i>Sample files</i> list and click <kbd>Load sample</kbd> (no download needed)</td>
</tr>
<tr>
<td><b>4️⃣</b></td>
<td><b>Check the preview.</b> Columns are detected for you: <code>Timestamp</code> → time, <code>CPU Usage</code> → measurement</td>
</tr>
<tr>
<td><b>5️⃣</b></td>
<td>Press <kbd>Run analysis</kbd> and explore: <b>hover</b> the charts, <b>click</b> the legend chips and the KPI cards</td>
</tr>
</table>

> [!TIP]
> Don't have the project on your machine yet? Download just the file:
> [raw `server_cpu_usage.csv`](https://raw.githubusercontent.com/Mokhalil101/smart-monitor/main/data/samples/server_cpu_usage.csv) (right-click → *Save link as…*), then upload it in the app.

### What you should see

The file contains **7 missing readings** (6 blank cells and one `N/A`) and **3 corrupted readings** (two spikes up, one drop), on top of a slow upward trend with a daily-style wave.

| Check | Expected result |
|---|---|
| 🔵 Records / valid | **240** / **230** |
| 🟠 Missing measurements | **7** (estimated by interpolation) |
| 🔴 Anomalies detected | **3** (replaced in the cleaned series; raw stays visible) |
| 🟡 Trend | about **+0.042** percentage points per minute |
| 🟣 Threshold 50 % | **CROSSED** (an *observed* crossing, solved by Bisection and Newton) |
| 🟢 Current value / RK4 forecast | about **43.0 %** now, **53.2 %** after 20 min |
| ⏱ Time axis | converted from the date-time column to **minutes** automatically |

<details>
<summary><b>🧪 More files to play with</b> (click to expand)</summary>

<br>

All of them live in [`data/samples/`](data/samples) and are also in the app's *Sample files* list.

| File | What it demonstrates |
|---|---|
| [`server_cpu_usage.csv`](data/samples/server_cpu_usage.csv) | ⭐ Start here: date-time column, gaps, spikes, rising trend |
| [`standard_with_ground_truth.csv`](data/samples/standard_with_ground_truth.csv) | The standard schema, with a ground-truth column for validation |
| [`different_column_names.csv`](data/samples/different_column_names.csv) | `elapsed_time` / `CPU Usage` are detected automatically |
| [`missing_measurements.csv`](data/samples/missing_measurements.csv) | Blank, `N/A` and text cells |
| [`corrupted_measurements.csv`](data/samples/corrupted_measurements.csv) | Three spikes the anomaly detector must find |
| [`unequal_spacing.csv`](data/samples/unequal_spacing.csv) | Irregular time steps (Simpson's rule reports it needs equal spacing) |
| [`cooling_temperature.csv`](data/samples/cooling_temperature.csv) | A non-CPU series that falls over time |
| [`european_semicolon_datetime.csv`](data/samples/european_semicolon_datetime.csv) | `;` delimiter, decimal commas, date-times |
| [`no_time_column.csv`](data/samples/no_time_column.csv) | No time column: the row index is used, with a notice |
| [`duplicate_timestamps.csv`](data/samples/duplicate_timestamps.csv) | Blocked until you choose keep first / last / average |
| [`invalid_timestamps.csv`](data/samples/invalid_timestamps.csv) | Blocked until you choose to skip the bad rows |
| [`invalid_time_order.csv`](data/samples/invalid_time_order.csv) | Blocked until you choose to sort by time |

</details>

---

<a id="what-it-does"></a>

## 🎯 What it does

SMART MONITOR takes one measurement series (CPU utilization is the demo, but any numeric series works: temperature, load, sensor readings…) and answers a practical question: **will it cross my threshold, and when?**

It cleans the data, then applies seven numerical stages, each implemented by hand in [`engine/numerical_methods/`](engine/numerical_methods):

| ID | Stage | What it computes |
|:-:|---|---|
| 🟠 **A** | Confidence & error | Absolute / relative / percent error, accept or reject against a tolerance |
| 🟢 **B** | Interpolation | Fills missing and corrupted readings; labels each estimate *interpolation* (bounded) or *extrapolation* (unbounded) |
| 🔵 **C** | Least squares | Slope, intercept, residuals, SSE; raw vs cleaned trend |
| 🔴 **D** | Root finding | **Bisection** and **Newton-Raphson** for the threshold crossing, marked *observed* vs *projected* |
| 🟣 **E** | Differentiation | Forward, backward, central differences and the second derivative |
| 🟡 **F** | Integration | Trapezoidal rule, Simpson 1/3, cumulative integral |
| 🟤 **G** | ODE prediction | **Euler** vs **RK4** on `dy/dt = k(L − y)`, compared with the exact solution |

**Demo dataset at a glance** (60 readings, seed 42):

| Result | Value |
|---|---|
| Observations / valid / missing / anomalies | 60 / 58 / 1 / 1 |
| Trend | about **+0.2285** percentage points per minute |
| Threshold 50 % | **CROSSED** at about **32.83 min** (observed; Bisection and Newton agree) |
| Accumulated load | about **2674.7 %·min** |
| RK4 forecast (+10 min) | about **57.92 %** |

---

<a id="dashboard"></a>

## ✨ Interactive dashboard

<table>
<tr>
<td width="50%">

🖱️ **Hover any chart**<br>
Crosshair and tooltip with the exact value of every series.

🏷️ **Click a legend chip**<br>
Show or hide a series.

🧭 **Click a KPI card**<br>
Jump to the page that explains it.

</td>
<td width="50%">

🎨 **Colour follows meaning**<br>
<kbd>raw</kbd> orange · <kbd>cleaned</kbd> blue · <kbd>trend</kbd> yellow · <kbd>anomaly</kbd> red · <kbd>threshold</kbd> purple (colour-blind-validated palette)

🌗 **Light / dark** theme and a layout that works down to phone width.

⚡ **Loading overlay** and clear error messages at every step.

</td>
</tr>
</table>

![Overview dashboard](docs/screenshots/overview.png)

| Upload, detection and validation | Numerical Lab |
|---|---|
| ![Upload and validation](docs/screenshots/upload-and-validation.png) | ![Numerical lab](docs/screenshots/numerical-lab.png) |

![Decision center, light theme](docs/screenshots/decision-light.png)

---

<a id="your-data"></a>

## 📥 Using your own data

1. Open **Data Studio** → <kbd>Upload file…</kbd>, or **drag a `.csv` anywhere onto the page** (max 2 MB).
2. Review the file details, the **detected columns** and a **preview of the first 20 rows exactly as in the file**.
3. Confirm or change the **time**, **measurement**, optional **ground-truth** and **status** columns and the time unit.
4. Fix anything marked ✕ in the validation report.
5. Press <kbd>Run analysis</kbd>. Every page now shows results for *that* file only.

Upload another file at any time without refreshing. Nothing leaves your browser and your file is never modified.

<details>
<summary><b>📋 Accepted CSV formats</b></summary>

<br>

Only **one numeric measurement column** is required. The preferred schema is:

```csv
timestamp,time_minutes,cpu_utilization,ground_truth,measurement_status
2026-01-01 00:00:00,0.0,34.899,35.0,ok
```

| Your header | Detected as |
|---|---|
| `CPU Usage`, `cpu_percent`, `utilization`, `load`, `temperature_c`, `value` | measurement |
| `time`, `time_minutes`, `elapsed_time`, `Time (s)`, `Timestamp`, `datetime` | time |
| `ground_truth`, `truth`, `reference` | ground truth (validation only) |
| `status`, `measurement_status`, `flag` | status labels |

Also handled: UTF-8 BOM, UTF-16, Windows-1252, `,` `;` tab `|` delimiters, decimal commas (`12,5`), `45%` values, date-time strings, headerless files, and any line-ending style. If detection is ambiguous you are asked to confirm, and you can always pick columns by hand.

</details>

<details>
<summary><b>🛡️ What happens to problem data</b></summary>

<br>

Raw values are **never altered**. Anything the app interprets is reported in the validation panel.

| Situation | Behaviour |
|---|---|
| Empty file, header only, binary file, `.xlsx`, `.json`… | Rejected with a clear message |
| Over 2 MB | Rejected before it is read |
| Malformed CSV (bad quoting, ragged rows) | Message with the line number |
| Blank, `N/A` or text in the measurement column | Counted as a **missing measurement**, estimated by interpolation |
| Spikes / corrupted readings | Detected from the measurements alone, replaced in the *cleaned* series (raw stays visible) |
| Unequal time intervals | Allowed (Simpson's rule reports that it needs equal spacing) |
| Invalid timestamps | Blocked until you choose **skip those rows** |
| Out-of-order timestamps | Blocked until you choose **sort by time** |
| Duplicate timestamps | Blocked until you choose **keep first / last / average** |
| No time column | Row index is used, with a visible notice |
| Fewer than 5 records or valid values | Blocked |

</details>

<details>
<summary><b>🎛️ Data Studio controls</b></summary>

<br>

| Control | Effect |
|---|---|
| Remove file | Clears the staged upload; the active dataset is untouched |
| Re-run analysis | Recomputes with the current parameters |
| Reset analysis | Clears results and restores default parameters |
| Clear dataset | Empties the dashboard |
| Return to demo dataset | Restores the original bundled dataset |
| Generate synthetic dataset | Seeded generator (seed, N = 40–100), created in memory |
| Sample files | 14 bundled CSVs covering every case above |

</details>

---

<a id="run-locally"></a>

## 🖥️ Run it locally

### Windows
1. Install [Python 3](https://www.python.org/downloads/) and tick **Add python.exe to PATH**.
2. Download or clone this repository.
3. Double-click **`run.bat`**. Your browser opens at <http://localhost:8000>.

### macOS / Linux
```bash
chmod +x run.sh   # first time only
./run.sh
```

### Any platform
```bash
python -m http.server 8000      # Windows PowerShell: py -m http.server 8000
# then open http://localhost:8000
```

> [!IMPORTANT]
> The page **must be served over HTTP**. Opening `index.html` by double-click will not work (browsers block loading the Python files).
> The first load downloads Pyodide (~10 MB) from the jsDelivr CDN; the browser caches it afterwards.

<details>
<summary><b>📴 Fully offline use</b></summary>

```bash
npm i pyodide@0.26.4
mkdir -p vendor/pyodide && cp node_modules/pyodide/* vendor/pyodide/
```
The app tries the CDN first and falls back to `vendor/pyodide/` automatically.
</details>

<details>
<summary><b>🐳 Docker</b></summary>

```bash
docker build -t smart-monitor . && docker run -p 8000:8000 smart-monitor
```
</details>

<details>
<summary><b>🌐 Publish it yourself with GitHub Pages</b></summary>

There is nothing to build. In your repository: **Settings → Pages → Deploy from a branch → `main` / root**. The app is then served at `https://<your-user>.github.io/<repo-name>/` (the *Live demo* badge at the top points there).
</details>

---

<a id="troubleshooting"></a>

## 🛠️ Troubleshooting

| Problem | Fix |
|---|---|
| Blank page or "failed to load Python files" | You opened `index.html` by double-click. Serve it over HTTP (see above). |
| `Address already in use` | Port 8000 is busy. Use another one: `python -m http.server 8080`. |
| Stuck on the loading overlay | The first load needs internet to download Pyodide (~10 MB). Check the connection, or set up [offline use](#run-locally). |
| `python` is not recognised on Windows | Reinstall Python and tick **Add python.exe to PATH**, or use `py -m http.server 8000`. |
| A file is rejected | See *What happens to problem data* in [Using your own data](#your-data). |

---

<a id="architecture"></a>

## 🏗️ Architecture

```mermaid
flowchart LR
    CSV([CSV file]):::file --> UI["index.html<br/>upload, preview, state"]:::ui
    UI -->|JSON| LOAD
    subgraph PY["Pyodide: Python in WebAssembly, in your browser"]
        LOAD["dataset_loader.py<br/>parse, detect, validate"]:::py --> PIPE["pipeline.py"]:::py
        PIPE --> NM["numerical_methods/<br/>A confidence · B interpolation · C regression<br/>D roots · E differentiation · F integration · G ODE"]:::math
    end
    NM -->|JSON results| UI
    UI --> PAGES(["Overview · Lab · Prediction<br/>Decision · Reports"]):::ui
    classDef file fill:#cab5a7,stroke:#0f4454,color:#0f4454
    classDef ui fill:#257de0,stroke:#0f4454,color:#ffffff
    classDef py fill:#00b894,stroke:#0f4454,color:#ffffff
    classDef math fill:#f47230,stroke:#0f4454,color:#ffffff
```

* **No backend.** `index.html` fetches the `.py` files, writes them into Pyodide's virtual file system and imports `pipeline`.
* **One engine, three front doors.** The browser, the command line (`main.py`) and the tests all call the same Python files. JavaScript only draws; it never re-implements a numerical method.
* **Standard library only.** No numpy, pandas or scipy.
* **Large files stay responsive.** Anomaly detection and interpolation are linear-time, and charts are decimated for drawing only (calculations always use every point). A 1.9 MB, 144,557-row file analyses in about 7 seconds in the browser.

<details>
<summary><b>📁 Project structure</b></summary>

```text
index.html                    UI, application state, upload workflow
assets/theme.css              Sand #cab5a7 / Forest #0f4454 theme + data colours
engine/
  dataset_loader.py           CSV parsing, column detection, validation
  pipeline.py                 integration layer (all 7 stages) + browser API
  numerical_methods/          modules A–G
main.py                       command-line entry point
scripts/generate_dataset.py   reproducible synthetic dataset
data/                         demo data, metadata, sample CSVs (incl. server_cpu_usage.csv)
tests/                        pytest suite + browser end-to-end test
docs/                         SRS, dataset card, team responsibilities, banner, screenshots
reports/                      JSON report, PDF report and its builder
```

</details>

---

<a id="command-line"></a>

## ⌨️ Command line

```bash
python main.py                                   # demo data, writes reports/report.json
python main.py data/samples/server_cpu_usage.csv # the sample file, columns auto-detected
python main.py my.csv --time elapsed --value "CPU Usage" --truth actual
python main.py my.csv --index-time               # ignore time columns, use row index
python scripts/generate_dataset.py --seed 42 --n 60
```

---

<a id="testing"></a>

## ✅ Testing

```bash
pip install pytest
python -m pytest tests -q                # 43 unit tests
```

Browser end-to-end test: real Chromium, real Pyodide, **82 checks** covering the upload workflow, validation, column mapping, state reset between datasets, HTML-injection safety, a ~2 MB file and phone-width layout.

```bash
pip install playwright && playwright install chromium
python tests/e2e/run_e2e.py                          # uses the CDN
python tests/e2e/run_e2e.py --pyodide-dir DIR        # offline, DIR = a Pyodide 0.26.4 folder
```

The numerical methods are also checked by eight built-in academic scenarios (bottom of the **Numerical Lab** page), for example Newton and bisection both solving `x² − 2 = 0`, RK4 beating Euler at two step sizes, and the truncation-vs-rounding error curve of finite differences.

---

<a id="limitations"></a>

## ⚠️ Limitations

> [!WARNING]
> * The trend is **linear** and the ODE is a **first-order response**: mathematical demonstrations, not guaranteed forecasts. Projected crossings are extrapolations and are labelled as such.
> * Analysis runs on the main browser thread, so very large files pause the page for a few seconds (a loading overlay is shown).
> * A straight line over a periodic signal is biased. In the demo data the fitted slope is 0.2285 while the underlying trend is 0.35 per minute, because the 30-minute wave leaks into the fit.
> * Day/month dates such as `03/04/2026` are ambiguous; day-first is assumed and you are warned.
> * A time column recognised only from its values (no telling name) is a guess, and you are asked to confirm it.

## 📚 Documentation

[SRS](docs/SRS.md) · [Dataset card](docs/DATASET_CARD.md) · [Team responsibilities](docs/TEAM_RESPONSIBILITIES.md) · [PDF report](reports/SMART_MONITOR_Report.pdf) (rebuild with `python reports/build_report.py`, needs `reportlab` and `matplotlib`)

## 🤝 Contributing

Issues and pull requests are welcome. Before opening a pull request, run `python -m pytest tests -q` and, if you touched the UI, the browser test in [Testing](#testing). Keep the rule that **JavaScript only draws; every numerical method lives in Python**.

## 👤 Author

**Mohamed Taha** · [GitHub](https://github.com/Mokhalil101) · [LinkedIn](https://www.linkedin.com/in/imohamedtaha3)

<a id="license"></a>

## 📄 License

Released under the [MIT License](LICENSE).

<div align="center">

<sub>Built with Python · Pyodide · plain JavaScript &nbsp;|&nbsp; Theme: Sand <code>#cab5a7</code> + Forest <code>#0f4454</code></sub>

</div>
