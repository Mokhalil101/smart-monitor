import math, os, sys, pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "engine"))
from numerical_methods.confidence import report_error
from numerical_methods.interpolation import interpolate
from numerical_methods.regression import line_fit
from numerical_methods.root_finding import bisection, newton
from numerical_methods.differentiation import *
from numerical_methods.integration import trapz, simpson
from numerical_methods.ode import euler_solve, rk4_solve, load_model

def test_confidence():
    assert report_error(104, 100, 0.05)["accepted"] is True      # 4% error, 5% tol
    assert report_error(110, 100, 0.05)["accepted"] is False
    assert report_error(1, 0)["accepted"] is False
    assert report_error(5)["accepted"] is None
    with pytest.raises(ValueError): report_error(float("nan"), 1)

def test_interp():
    r = interpolate([0, 1, 2], [0, 10, 20], 1.5); assert r["value"] == 15 and r["mode"] == "interpolation"
    assert interpolate([0, 1, 2], [0, 10, 20], 3)["mode"] == "extrapolation"
    with pytest.raises(ValueError): interpolate([0, 0], [1, 2], 0)
    assert interpolate([0, 1, 2], [0, 10, 20], 1.5)["confidence"]["bound"] == [10, 20]
    c = interpolate([0, 1, 2], [0, 10, 20], 5)["confidence"]
    assert c["level"] == "unbounded" and c["distance_outside"] == 3

def test_fit():
    r = line_fit([0, 1, 2, 3], [1, 3, 5, 7]); assert math.isclose(r["slope"], 2) and math.isclose(r["intercept"], 1) and r["sse"] < 1e-20
    with pytest.raises(ValueError): line_fit([1, 1], [1, 2])

def test_roots():
    f, df = (lambda x: x * x - 2), (lambda x: 2 * x)
    assert math.isclose(bisection(f, 0, 2)["root"], math.sqrt(2), abs_tol=1e-7)
    assert math.isclose(newton(f, df, 1)["root"], math.sqrt(2), abs_tol=1e-9)
    with pytest.raises(ValueError): bisection(f, 2, 3)          # no sign change
    with pytest.raises(ValueError): newton(f, df, 0)            # zero derivative
    assert bisection(f, 0, 2, tol=1e-12, max_iter=3)["converged"] is False

def test_diff():
    assert math.isclose(central_difference(math.sin, 0, 1e-4), 1, rel_tol=1e-6)
    assert math.isclose(second_derivative(math.sin, 1, 1e-3), -math.sin(1), rel_tol=1e-4)
    with pytest.raises(ValueError): forward_difference(math.sin, 0, 0)
    with pytest.raises(ValueError): backward_difference(math.sin, 0, -1)

def test_integration():
    x = [i / 4 for i in range(5)]; y = [v * v for v in x]
    assert math.isclose(simpson(x, y), 1 / 3, rel_tol=1e-12) and abs(trapz(x, y) - 1 / 3) < 0.02
    with pytest.raises(ValueError): simpson([0, 1, 2, 3], [0, 1, 4, 9])   # odd intervals
    with pytest.raises(ValueError): simpson([0, 1, 3], [0, 1, 4])         # unequal spacing

def test_ode():
    f, exact = load_model(0.5, 80)
    for h in (0.5, 0.1):
        te, ye = euler_solve(f, 0, 20, h, 5); tr, yr = rk4_solve(f, 0, 20, h, 5)
        assert abs(yr[-1] - exact(5, 20)) < abs(ye[-1] - exact(5, 20))
    assert abs(yr[-1] - exact(5, 20)) < 1e-6
    with pytest.raises(ValueError): euler_solve(f, 0, 1, 0, 5)

def test_required_names_and_aliases():
    import numerical_methods.confidence as c, numerical_methods.regression as r, numerical_methods.ode as o
    assert c.report_error is c.error_report and r.line_fit is r.fit_line
    assert o.euler_solve is o.solve_euler and o.rk4_solve is o.solve_rk4

# ---- Four cases per member (valid, boundary, invalid, hand-calculated comparison) ----
def test_A_four_cases():
    assert report_error(100, 100)["accepted"] is True                                  # valid
    assert report_error(105, 100, 0.05)["accepted"] is True                            # boundary: exactly 5%
    with pytest.raises(ValueError): report_error(1, 1, -0.1)                           # invalid
    r = report_error(90, 100, 0.05)                                                    # hand: abs 10, rel 0.1, 10%
    assert (r["abs_error"], r["pct_error"], r["accepted"]) == (10, 10.0, False)

def test_B_four_cases():
    assert interpolate([1, 3], [2, 8], 2)["value"] == 5                                # valid / hand: 2+(6)(1)/2
    assert interpolate([1, 3], [2, 8], 3)["value"] == 8                                # boundary: at a node
    with pytest.raises(ValueError): interpolate([1, 1, 3], [2, 4, 8], 2)               # invalid: duplicate x
    assert interpolate([1, 3], [2, 8], 4)["value"] == 11                               # hand extrapolation: 2+3*3

def test_C_four_cases():
    r = line_fit([0, 1, 2], [1, 3, 5]); assert (round(r["slope"], 12), round(r["intercept"], 12)) == (2, 1)  # valid
    assert line_fit([0, 1], [3, 7])["sse"] == 0                                        # boundary: 2 points
    with pytest.raises(ValueError): line_fit([2, 2, 2], [1, 2, 3])                     # invalid
    r = line_fit([1, 2, 3], [2, 4, 5])                                                 # hand: a=1.5, b=2/3, SSE=1/6
    assert math.isclose(r["slope"], 1.5) and math.isclose(r["intercept"], 2 / 3) and math.isclose(r["sse"], 1 / 6)

def test_D_four_cases():
    f, df = (lambda x: x * x - 2), (lambda x: 2 * x)
    assert bisection(f, 0, 2)["converged"] and newton(f, df, 1)["converged"]           # valid
    assert bisection(lambda x: x - 1, 1, 3)["root"] == 1                               # boundary: root at endpoint
    with pytest.raises(ValueError): bisection(f, 2, 3)                                 # invalid: no sign change
    assert math.isclose(newton(f, df, 1, 1e-12)["root"], 2 ** 0.5, rel_tol=1e-12)      # hand: sqrt(2)

def test_E_four_cases():
    f = lambda x: x * x
    assert math.isclose(central_difference(f, 1, 0.1), 2.0)                            # valid / hand: 2.0
    assert math.isclose(forward_difference(f, 1, 0.1), 2.1) and math.isclose(backward_difference(f, 1, 0.1), 1.9)  # hand
    assert math.isclose(second_derivative(f, 1, 0.1), 2.0, rel_tol=1e-9)               # hand: f''=2
    with pytest.raises(ValueError): central_difference(f, 1, 0)                        # invalid h
    assert math.isclose(central_difference(f, 1, 1e-6), 2.0, rel_tol=1e-6)             # boundary: very small h

def test_F_four_cases():
    x, y = [0, 1, 2], [0, 1, 4]
    assert math.isclose(trapz(x, y), 3.0) and math.isclose(simpson(x, y), 8 / 3)       # hand: 1/2+5/2 ; (1/3)(0+4+4)
    assert trapz([0, 1], [5, 5]) == 5                                                  # boundary: one interval
    with pytest.raises(ValueError): simpson([0, 1, 2, 3], [0, 1, 4, 9])                # invalid: odd intervals
    with pytest.raises(ValueError): trapz([0, 2, 1], [0, 1, 2])                        # invalid: x not increasing

def test_G_four_cases():
    f = lambda t, y: -y
    _, ye = euler_solve(f, 0, 1, 0.5, 1); assert ye == [1, 0.5, 0.25]                  # hand: Euler 1 -> .5 -> .25
    _, yr = rk4_solve(f, 0, 1, 0.5, 1); g = 1 - .5 + .125 - .5 ** 3 / 6 + .5 ** 4 / 24
    assert math.isclose(yr[-1], g * g)                                                 # hand: RK4 growth factor squared
    assert len(euler_solve(f, 0, 1, 1, 1)[0]) == 2                                     # boundary: single step
    with pytest.raises(ValueError): euler_solve(f, 0, 1, 0.3, 1)                       # invalid: h does not divide span
