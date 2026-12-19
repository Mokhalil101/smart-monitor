"""Module E - finite differences."""
def _chk(h):
    if not h > 0:
        raise ValueError("h must be positive")
def forward_difference(f, x, h):
    _chk(h); return (f(x + h) - f(x)) / h
def backward_difference(f, x, h):
    _chk(h); return (f(x) - f(x - h)) / h
def central_difference(f, x, h):
    _chk(h); return (f(x + h) - f(x - h)) / (2 * h)
def second_derivative(f, x, h):
    _chk(h); return (f(x + h) - 2 * f(x) + f(x - h)) / (h * h)
