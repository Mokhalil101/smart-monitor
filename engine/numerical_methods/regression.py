"""Module C - least squares line y = a*x + b (normal equations)."""
import math

def line_fit(x_values, y_values):
    n = len(x_values)
    if n != len(y_values) or n < 2:
        raise ValueError("need >= 2 points and equal-length x/y")
    if not all(math.isfinite(v) for v in list(x_values) + list(y_values)):
        raise ValueError("all inputs must be finite")
    sx, sy = sum(x_values), sum(y_values)
    sxy = sum(x * y for x, y in zip(x_values, y_values))
    sxx = sum(x * x for x in x_values)
    den = n * sxx - sx * sx
    if den == 0:
        raise ValueError("x-values are all identical; slope undefined")
    a = (n * sxy - sx * sy) / den
    b = (sy - a * sx) / n
    pred = [a * x + b for x in x_values]
    res = [y - p for y, p in zip(y_values, pred)]
    return {"slope": a, "intercept": b, "predicted": pred, "residuals": res,
            "sse": sum(r * r for r in res)}

fit_line = line_fit  # backward-compatible alias
