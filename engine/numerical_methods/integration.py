"""Module F - trapezoidal and Simpson 1/3 rules on tabulated data."""
import math

def _validate(x, y):
    if len(x) != len(y) or len(x) < 2:
        raise ValueError("need >= 2 points and equal-length x/y")
    if not all(math.isfinite(v) for v in list(x) + list(y)):
        raise ValueError("all inputs must be finite")
    if any(x[i + 1] <= x[i] for i in range(len(x) - 1)):
        raise ValueError("x must be strictly increasing")

def trapz(x, y):
    _validate(x, y)
    return sum((x[i + 1] - x[i]) * (y[i] + y[i + 1]) / 2 for i in range(len(x) - 1))

def simpson(x, y):
    _validate(x, y)
    n = len(x) - 1
    if n % 2 != 0:
        raise ValueError("Simpson 1/3 requires an even number of intervals")
    h = (x[-1] - x[0]) / n
    if any(abs((x[i + 1] - x[i]) - h) > 1e-9 * max(1.0, abs(h)) for i in range(n)):
        raise ValueError("Simpson 1/3 requires equal spacing")
    odd = sum(y[i] for i in range(1, n, 2))
    even = sum(y[i] for i in range(2, n, 2))
    return h / 3 * (y[0] + 4 * odd + 2 * even + y[-1])
