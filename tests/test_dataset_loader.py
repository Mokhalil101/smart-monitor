"""Upload / parsing / column-detection / validation tests (pure Python, no browser)."""
import glob, json, math, os, random, sys
ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "engine"))
import pytest, dataset_loader as D, pipeline


def rows(n, f):
    return "\n".join(f(i) for i in range(n))


def build(text, mapping=None):
    return D.evaluate(text, "t.csv", mapping)


def test_standard_schema_detected():
    text = open(os.path.join(ROOT, "data/processed/server_metrics.csv")).read()
    s = D.inspect_csv(text)["suggest"]
    assert (s["time"], s["value"], s["truth"], s["status"]) == ("time_minutes", "cpu_utilization", "ground_truth", "measurement_status")
    ds, rep = build(text)
    assert rep["ok"] and len(ds["t"]) == 60 and ds["y"].count(None) == 1 and ds["time_unit"] == "min"


@pytest.mark.parametrize("header,tcol,vcol", [
    ("time,CPU Usage", "time", "CPU Usage"), ("elapsed_time,cpu_percent", "elapsed_time", "cpu_percent"),
    ("Time (s),utilization", "Time (s)", "utilization"), ("minutes,load", "minutes", "load"),
    ("time_minutes,temperature_c", "time_minutes", "temperature_c")])
def test_column_name_variants(header, tcol, vcol):
    s = D.inspect_csv(header + "\n" + rows(12, lambda i: f"{i},{30 + i}"))["suggest"]
    assert s["time"] == tcol and s["value"] == vcol


def test_response_time_is_not_a_time_axis():
    s = D.inspect_csv("response_time,requests\n" + rows(10, lambda i: f"{(i * 7) % 5 + 1},{i}"))["suggest"]
    assert s["time"] != "response_time" and s["value"] == "response_time" or s["time"] == D.INDEX
    if s["time"] == "requests":
        assert s["ambiguous_time"]          # a guess from values alone must ask the user to confirm


def test_bom_semicolon_decimal_comma_datetime():
    text = "\ufeffZeitstempel;CPU Auslastung\n" + rows(12, lambda i: f"2026-03-01 10:{i:02d}:00;{30 + i},5")
    ds, rep = build(text)
    assert rep["ok"] and ds["time_mode"] == "datetime" and ds["time_unit"] == "min"
    assert ds["t"][:3] == [0.0, 1.0, 2.0] and ds["y"][0] == 30.5


def test_no_time_column_uses_index_and_says_so():
    ds, rep = build("cpu_usage\n" + rows(8, lambda i: str(40 + i)))
    assert ds["time_mode"] == "index" and ds["t"] == [float(i) for i in range(8)]
    assert any("row index" in c["detail"] for c in rep["checks"])


def test_missing_and_non_numeric_values_are_counted_not_modified():
    text = "time_minutes,cpu_utilization\n" + rows(12, lambda i: f"{i}," + ("" if i == 3 else "N/A" if i == 5 else "err" if i == 6 else str(40 + i)))
    ds, rep = build(text)
    assert rep["stats"]["missing_blank"] == 2 and rep["stats"]["non_numeric"] == 1
    assert ds["y"][3] is None and ds["y"][5] is None and ds["y"][6] is None and ds["y"][4] == 44.0
    assert any(c["level"] == "warn" for c in rep["checks"])


def test_invalid_timestamps_block_unless_skipped():
    text = "time,v\n" + rows(10, lambda i: ("abc" if i == 4 else str(i)) + f",{i}")
    ds, rep = build(text)
    assert ds is None and not rep["ok"] and "bad_time" in rep["issues"]
    ds, rep = build(text, {"bad_time": "skip"})
    assert rep["ok"] and len(ds["t"]) == 9


def test_unsorted_and_duplicates_policies():
    uns = "time,v\n0,1\n1,2\n3,3\n2,4\n4,5\n5,6\n6,7"
    assert build(uns)[0] is None
    ds, rep = build(uns, {"unsorted": "sort"})
    assert ds["t"] == [0, 1, 2, 3, 4, 5, 6] and ds["y"][2] == 4.0
    dup = "time,v\n0,1\n1,2\n1,4\n2,5\n3,6\n4,7\n5,8"
    assert build(dup)[0] is None and "duplicates" in build(dup)[1]["issues"]
    assert build(dup, {"duplicates": "first"})[0]["y"][1] == 2.0
    assert build(dup, {"duplicates": "last"})[0]["y"][1] == 4.0
    assert build(dup, {"duplicates": "mean"})[0]["y"][1] == 3.0


@pytest.mark.parametrize("text,msg", [
    ("", "empty"), ("  \n\n ", "empty"), ("a,b\n", "no data rows"), ("PK\x03\x04\x00abc", "binary")])
def test_fatal_inputs_raise_readable_errors(text, msg):
    with pytest.raises(ValueError, match=msg):
        D.inspect_csv(text)


def test_malformed_and_too_small_and_too_large():
    with pytest.raises(ValueError, match="malformed"):
        D.inspect_csv("a,b\n" + "\n".join('1,"x' for _ in range(8)))
    ds, rep = build("t,v\n1,2\n2,3\n")
    assert ds is None and rep["checks"][-1]["title"] == "Too few records"
    with pytest.raises(ValueError, match="too large"):
        D.inspect_csv("t,v\n" + "1,2\n" * 1_000_000)


def test_non_numeric_measurement_column_rejected():
    ds, rep = build("a,b\n" + rows(10, lambda i: "foo,bar"))
    assert ds is None and any(c["level"] == "error" for c in rep["checks"])
    ds, rep = build("t,v,w\n" + rows(10, lambda i: f"{i},{i},x"), {"value": "w"})
    assert ds is None and "not numeric" in rep["checks"][-1]["title"]


def test_user_mapping_is_what_reaches_the_engine():
    text = "time,alpha,beta\n" + rows(20, lambda i: f"{i},{i * 2},{100 - i}")
    a, _ = build(text, {"value": "alpha"})
    b, _ = build(text, {"value": "beta"})
    assert a["y"][5] == 10.0 and b["y"][5] == 95.0
    ra, rb = pipeline.analyze(a, {}), pipeline.analyze(b, {})
    assert ra["reg"]["slope"] == pytest.approx(2.0) and rb["reg"]["slope"] == pytest.approx(-1.0)
    assert build(text, {"value": "alpha", "time": "alpha"})[0] is None      # same column twice


def test_every_bundled_sample_loads_or_explains_why_not():
    expected_blocked = {"duplicate_timestamps.csv", "invalid_timestamps.csv", "invalid_time_order.csv"}
    for f in glob.glob(os.path.join(ROOT, "data/samples/*.csv")):
        ds, rep = D.evaluate(open(f, encoding="utf-8").read(), f)
        assert (ds is None) == (os.path.basename(f) in expected_blocked), f
        if ds:
            r = pipeline.analyze(ds, {})
            assert r["summary"]["total"] == len(ds["t"])


def test_uploaded_values_flow_through_all_seven_stages():
    random.seed(5)
    text = "time_minutes,cpu_utilization\n" + rows(80, lambda i: f"{i}," + ("" if i == 20 else f"{30 + 0.5 * i + random.gauss(0, .2):.3f}"))
    ds = pipeline.parse_csv(text)
    r = pipeline.analyze(ds, {})
    assert r["summary"]["missing"] == 1 and r["fills"][0]["index"] == 20
    assert r["reg"]["slope"] == pytest.approx(0.5, abs=0.02)
    assert r["roots"]["observed"] and r["roots"]["bisection"]["converged"] and r["roots"]["newton"]["converged"]
    assert r["diff"]["rows"] and r["integ"]["simpson"] > 0 and len(r["integ"]["cumulative"]) == 80
    assert r["ode"]["runs"][1]["rk4_max"] < r["ode"]["runs"][1]["euler_max"]
    assert all(v["passed"] for v in r["validation"])


def test_local_interpolation_equals_full_interpolation():
    from numerical_methods.interpolation import interpolate
    random.seed(1)
    xs = sorted(random.sample(range(0, 500), 60)); xs = [float(x) for x in xs]; ys = [random.random() * 9 for _ in xs]
    for x in [xs[0], xs[-1], xs[7], -5.0, 600.0, 33.3, 250.25, xs[1] + 0.001]:
        a, b = pipeline.local_interpolate(xs, ys, x), interpolate(xs, ys, x)
        assert a["value"] == pytest.approx(b["value"]) and a["mode"] == b["mode"]
        assert a["confidence"]["distance_outside"] == pytest.approx(b["confidence"]["distance_outside"])


def test_scale_free_parameters_other_time_units():
    ds, _ = build("time_s,temp\n" + rows(40, lambda i: f"{i * 0.01},{90 - i * 1.5}"))
    r = pipeline.analyze(ds, {})
    assert r["diff"]["rows"] and r["roots"]["observed"] and r["decision"]["status"] == "CROSSED"
    assert r["ode"]["H_used"] == pytest.approx(0.1)
    ds, _ = build("time_s,temp\n" + rows(40, lambda i: f"{i * 3600},{20 + i}"))
    assert pipeline.analyze(ds, {"H": 10.3 * 3600})["ode"]["H_used"] > 0     # non-multiple H is snapped, not an error


def test_api_wrappers_never_raise_and_return_json():
    out = json.loads(pipeline.api_inspect(json.dumps({"text": "", "name": "x"})))
    assert "error" in out and out["kind"] == "invalid"
    out = json.loads(pipeline.api_analyze(json.dumps({"ds": {"t": [1, 2], "y": [1, 2]}, "p": {}})))
    assert "error" in out
    out = json.loads(pipeline.api_generate(json.dumps({"seed": 3, "n": 50})))
    assert len(out["t"]) == 50 and out["source"] == "synthetic"
    assert math.isfinite(json.loads(pipeline.api_suggest(json.dumps({"ds": out})))["threshold"])


def test_generator_and_cli_pipeline_unchanged():
    a, b = pipeline.generate(42, 60), pipeline.generate(42, 60)
    assert a["y"] == b["y"] and a["modified"] == {"missing": 26, "corrupted": 43}
    r = pipeline.analyze(a, {})
    assert r["summary"]["missing"] == 1 and r["summary"]["anomalies"] >= 1
