# SRS — SMART MONITOR
**Purpose:** transform one time series into validated numbers, trend, threshold decision, accumulated load and a prediction using seven manually implemented numerical methods.
**Architecture:** static web page + Pyodide + Python engine (no server). Decision: all math must stay in Python and be shared by web, CLI and tests.
**Dataset schema:** `timestamp, time_minutes, cpu_utilization, ground_truth, measurement_status`. Ground truth is for validation only.
| Requirement | Implementation | Test |
|---|---|---|
| Error report (A) | `confidence.error_report` | tests/test_methods.py::test_confidence |
| Interpolation (B) | `interpolation.interpolate` | test_interp |
| Least squares (C) | `regression.fit_line` | test_fit |
| Bisection/Newton (D) | `root_finding` | test_roots |
| Differentiation (E) | `differentiation` | test_diff |
| Integration (F) | `integration` | test_integration |
| Euler/RK4 (G) | `ode` | test_ode |
| Upload, column detection, validation | `dataset_loader.py` | tests/test_dataset_loader.py, tests/e2e/run_e2e.py |
| Integration (H) | `pipeline.py`, `main.py` | tests/test_pipeline.py |
| 8 academic scenarios | `pipeline.validation_suite` | shown in Numerical Lab |
**Out of scope (by design):** backend API, accounts, database, ML models.
**Deviation from the original brief:** FastAPI/React/Docker-Vercel-Python backend were replaced by a Pyodide static site at the team's request.
