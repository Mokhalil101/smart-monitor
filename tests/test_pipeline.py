import os, sys
ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "engine"))
import pytest, pipeline

def _ds():
    return pipeline.parse_csv(open(os.path.join(ROOT, "data/processed/server_metrics.csv")).read())

def test_full_pipeline_same_dataset():
    r = pipeline.analyze(_ds(), {})
    s = r["summary"]
    assert s["total"] == 60 and s["missing"] == 1 and s["anomalies"] >= 1
    assert all(v["passed"] for v in r["validation"])
    assert r["ode"]["runs"][1]["rk4_max"] < r["ode"]["runs"][1]["euler_max"]

def test_corrupted_reading_detected_and_rejected():
    r = pipeline.analyze(_ds(), {})
    f = [x for x in r["fills"] if x["reason"] == "anomaly"][0]
    assert f["raw_check"]["accepted"] is False

def test_bad_csv_and_params():
    with pytest.raises(ValueError): pipeline.parse_csv("a,b\n1,2\n")
    with pytest.raises(ValueError): pipeline.analyze(_ds(), {"k": -1})
    with pytest.raises(ValueError): pipeline.generate(n=10)
