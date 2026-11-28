import math

import pytest

import statcurve

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

SEG = [(1, 1.0, 1.0), (10, 10.0, 0.5)]


def _s():
    return statcurve.StatCurve(SEG)

CASES = [
    ("value", lambda: abs(_s().value(1) - 1.0) < 1e-9),
    ("anchor", lambda: abs(_s().value(10) - 10.0) < 1e-9),
    ("monotone", lambda: _s().value(2) <= _s().value(5)),
    ("marginal", lambda: isinstance(_s().marginal(5), float)),
    ("diminish", lambda: _s().marginal(60) <= _s().marginal(40)),
    ("bad_segments", lambda: _raises(lambda: statcurve.StatCurve([]))),
    ("bad_order", lambda: _raises(lambda: statcurve.StatCurve([(10, 1.0, 1.0), (1, 0.0, 1.0)]))),
    ("bad_level", lambda: _raises(lambda: _s().value(0))),
    ("type", lambda: isinstance(_s().value(5), float)),
    ("det", lambda: _s().value(5) == _s().value(5)),
    ("nan", lambda: _raises(lambda: _s().value(float('nan')))),
    ("no_mut", lambda: _s().value(3) is not None),
    ("marginal_type", lambda: isinstance(_s().marginal(3), float)),
    ("high_level", lambda: isinstance(_s().value(99), float)),
    ("nonneg", lambda: _s().marginal(2) >= 0.0),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
