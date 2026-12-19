"""Module G - Euler and RK4 for dy/dt = f(t, y). Demo model: dy/dt = k(L - y)."""
import math

def _grid(t0, t_end, h):
    if h <= 0 or t_end <= t0:
        raise ValueError("need h > 0 and t_end > t0")
    n = round((t_end - t0) / h)
    if abs(t0 + n * h - t_end) > 1e-9 * max(1.0, abs(t_end)):
        raise ValueError("(t_end - t0) must be a multiple of h")
    return n

def euler_solve(f, t0, y0, h, t_end):
    n = _grid(t0, t_end, h); t, y = [t0], [y0]
    for i in range(n):
        y.append(y[-1] + h * f(t[-1], y[-1])); t.append(t0 + (i + 1) * h)
    return t, y

def rk4_solve(f, t0, y0, h, t_end):
    n = _grid(t0, t_end, h); t, y = [t0], [y0]
    for i in range(n):
        ti, yi = t[-1], y[-1]
        k1 = f(ti, yi); k2 = f(ti + h / 2, yi + h * k1 / 2)
        k3 = f(ti + h / 2, yi + h * k2 / 2); k4 = f(ti + h, yi + h * k3)
        y.append(yi + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)); t.append(t0 + (i + 1) * h)
    return t, y

def load_model(k, L):
    """Returns (f, analytic) for dy/dt = k(L-y); y(t)=L+(y0-L)e^{-kt}."""
    return (lambda t, y: k * (L - y)), (lambda t, y0: L + (y0 - L) * math.exp(-k * t))

solve_euler, solve_rk4 = euler_solve, rk4_solve  # backward-compatible aliases
