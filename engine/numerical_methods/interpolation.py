"""Module B - manual linear interpolation."""
import math

def interpolate(x_values, y_values, target_x):
    if len(x_values) != len(y_values) or len(x_values) < 2:
        raise ValueError("need >= 2 points and equal-length x/y")
    if not all(math.isfinite(v) for v in list(x_values) + list(y_values) + [target_x]):
        raise ValueError("all inputs must be finite")
    if len(set(x_values)) != len(x_values):
        raise ValueError("duplicate x-values are not allowed")
    pts = sorted(zip(x_values, y_values))
    xs = [p[0] for p in pts]
    mode = "interpolation" if xs[0] <= target_x <= xs[-1] else "extrapolation"
    i = 0
    if mode == "interpolation":
        while i < len(xs) - 2 and target_x > xs[i + 1]:
            i += 1
    elif target_x > xs[-1]:
        i = len(xs) - 2
    (x0, y0), (x1, y1) = pts[i], pts[i + 1]
    y = y0 + (y1 - y0) * (target_x - x0) / (x1 - x0)
    if mode == "interpolation":
        conf = {"level": "bounded", "bound": [min(y0, y1), max(y0, y1)], "gap": x1 - x0, "distance_outside": 0.0,
                "note": "Inside the data range: the estimate lies between its two neighbours; its error depends on curvature and noise in the gap."}
    else:
        d = target_x - xs[-1] if target_x > xs[-1] else xs[0] - target_x
        conf = {"level": "unbounded", "bound": None, "gap": x1 - x0, "distance_outside": d,
                "note": "Outside the data range: nothing constrains the estimate, so error can grow with distance."}
    return {"value": y, "mode": mode, "confidence": conf, "neighbors": [(x0, y0), (x1, y1)],
            "formula": "y = y0 + (y1-y0)*(x-x0)/(x1-x0)",
            "warning": "Extrapolation is unreliable." if mode == "extrapolation" else ""}
