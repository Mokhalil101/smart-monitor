"""Module A - measurement confidence and error analysis."""
import math

def report_error(measured, reference=None, tolerance=0.05):
    """Absolute/relative/percentage error and accept/reject (relative error <= tolerance)."""
    if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in (measured, tolerance)):
        raise ValueError("measured and tolerance must be finite numbers")
    if tolerance < 0:
        raise ValueError("tolerance must be >= 0")
    if reference is None:
        return {"measured": measured, "reference": None, "accepted": None,
                "note": "No ground truth: error cannot be computed, confidence is unverified."}
    if not math.isfinite(reference):
        raise ValueError("reference must be finite")
    abs_err = abs(measured - reference)
    if reference == 0:  # relative error undefined; accept only exact match
        return {"measured": measured, "reference": 0, "abs_error": abs_err, "rel_error": None,
                "pct_error": None, "accepted": abs_err == 0,
                "note": "Reference is zero: relative error undefined."}
    rel = abs_err / abs(reference)
    return {"measured": measured, "reference": reference, "abs_error": abs_err, "rel_error": rel,
            "pct_error": rel * 100, "accepted": rel <= tolerance, "note": ""}

error_report = report_error  # backward-compatible alias
