"""Reproducible synthetic CPU dataset (standard library only, same code as the web app).
Usage: python scripts/generate_dataset.py [--seed 42 --n 60]"""
import argparse, csv, datetime, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "engine"))
from pipeline import generate

def main(seed=42, n=60, out="data"):
    d = generate(seed, n)
    for sub in ("raw", "processed", "metadata"):
        os.makedirs(f"{out}/{sub}", exist_ok=True)
    start = datetime.datetime(2026, 1, 1)
    ts = [(start + datetime.timedelta(minutes=int(t))).isoformat(sep=" ") for t in d["t"]]
    def write(path, header, rows):
        with open(path, "w", newline="") as f:
            w = csv.writer(f); w.writerow(header); w.writerows(rows)
    write(f"{out}/raw/ground_truth.csv", ["timestamp", "time_minutes", "ground_truth"], zip(ts, d["t"], d["truth"]))
    write(f"{out}/raw/original_measurements.csv", ["timestamp", "time_minutes", "cpu_utilization"], zip(ts, d["t"], d["original"]))
    hdr = ["timestamp", "time_minutes", "cpu_utilization", "ground_truth", "measurement_status"]
    rows = [(a, b, "" if c is None else c, e, s) for a, b, c, e, s in zip(ts, d["t"], d["y"], d["truth"], d["status"])]
    write(f"{out}/processed/server_metrics.csv", hdr, rows)
    write(f"{out}/data.csv", hdr, rows)
    m, c = d["modified"]["missing"], d["modified"]["corrupted"]
    json.dump({"seed": seed, "n": n, "interval": "1 minute", "unit": "% CPU utilization", "noise_sigma": 0.02,
               "generated_on": datetime.date.today().isoformat(),
               "signal": "35 + 0.35*t + 8*sin(2*pi*t/30), clipped to [0,100]",
               "modifications": [f"index {m}: value removed (missing)", f"index {c}: +30 percentage points added (corrupted, known error)"]},
              open(f"{out}/metadata/dataset_metadata.json", "w"), indent=2)

if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--seed", type=int, default=42); p.add_argument("--n", type=int, default=60)
    a = p.parse_args(); main(a.seed, a.n)
