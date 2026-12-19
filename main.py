"""Module H entry point: run the complete 7-stage pipeline on one dataset.

  python main.py [csv] [--time COL] [--value COL] [--truth COL] [--index-time]
Columns are auto-detected unless given. Writes reports/report.json and prints a summary."""
import argparse, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "engine"))
import pipeline

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("csv", nargs="?", default="data/processed/server_metrics.csv")
ap.add_argument("--time", help="time column name")
ap.add_argument("--value", help="measurement column name")
ap.add_argument("--truth", help="optional ground-truth column name")
ap.add_argument("--index-time", action="store_true", help="ignore time columns and use the row index")
a = ap.parse_args()
mapping = {}
if a.time: mapping["time"] = a.time
if a.index_time: mapping["time"] = "__index__"
if a.value: mapping["value"] = a.value
if a.truth: mapping["truth"] = a.truth
try:
    text = open(a.csv, encoding="utf-8-sig", errors="replace").read()
    ds = pipeline.parse_csv(text, os.path.basename(a.csv), mapping or None)
    res = pipeline.analyze(ds, {})
except (OSError, ValueError) as e:
    sys.exit(f"error: {e}")
os.makedirs("reports", exist_ok=True)
json.dump(res, open("reports/report.json", "w"), indent=2)
print(json.dumps(res["summary"], indent=2))
for v in res["validation"]:
    print("PASS" if v["passed"] else "FAIL", v["name"])
