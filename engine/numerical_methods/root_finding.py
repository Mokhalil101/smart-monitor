"""Module D - bisection and Newton."""
import math

def bisection(f, a, b, tol=1e-8, max_iter=100):
    if a >= b or tol <= 0:
        raise ValueError("need a < b and tol > 0")
    fa, fb = f(a), f(b)
    if fa * fb > 0:
        raise ValueError("no sign change on [a, b]")
    if fa == 0:
        return {"root": a, "iterations": 0, "converged": True, "error_estimate": 0.0}
    if fb == 0:
        return {"root": b, "iterations": 0, "converged": True, "error_estimate": 0.0}
    for k in range(1, max_iter + 1):
        c = (a + b) / 2
        fc = f(c)
        if fc == 0 or (b - a) / 2 < tol:
            return {"root": c, "iterations": k, "converged": True, "error_estimate": (b - a) / 2}
        if fa * fc < 0:
            b = c
        else:
            a, fa = c, fc
    return {"root": (a + b) / 2, "iterations": max_iter, "converged": False, "error_estimate": (b - a) / 2}

def newton(f, df, x0, tol=1e-8, max_iter=50):
    if tol <= 0 or not math.isfinite(x0):
        raise ValueError("invalid tol or x0")
    x = x0
    for k in range(1, max_iter + 1):
        d = df(x)
        if d == 0 or not math.isfinite(d):
            raise ValueError("derivative is zero or invalid")
        xn = x - f(x) / d
        if not math.isfinite(xn):
            raise ValueError("iteration diverged")
        if abs(xn - x) < tol:
            return {"root": xn, "iterations": k, "converged": True, "error_estimate": abs(xn - x)}
        x = xn
    return {"root": x, "iterations": max_iter, "converged": False, "error_estimate": abs(xn - x)}
