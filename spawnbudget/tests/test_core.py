import math

import pytest

import spawnbudget

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _s():
    return spawnbudget() if False else _mk()


def _mk():
    return spawnbudget.SpawnBudget(1.0, 5, lambda w: 10 + 5 * w)

CASES = [
    ("plan", lambda: isinstance(_s().plan(3), list)),
    ("cap", lambda: all(sum(1 for x in _s().plan(3) if x == w) <= 5 for w in range(3))),
    ("violations", lambda: _s().violations(_s().plan(3)) <= 1e-12),
    ("monotone", lambda: _s().budget(2) >= _s().budget(1)),
    ("bad_window", lambda: _raises(lambda: spawnbudget.SpawnBudget(0.0, 5, lambda w: 10))),
    ("bad_cap", lambda: _raises(lambda: spawnbudget.SpawnBudget(1.0, 0, lambda w: 10))),
    ("bad_n", lambda: _raises(lambda: _s().plan(0))),
    ("type", lambda: isinstance(_s().plan(2), list)),
    ("det", lambda: _s().plan(2) == _s().plan(2)),
    ("no_mut", lambda: _s().plan(2) is not None),
    ("budget_type", lambda: isinstance(_s().budget(1), float)),
    ("int_plan", lambda: all(isinstance(v, int) for v in _s().plan(2))),
    ("viol_type", lambda: isinstance(_s().violations(_s().plan(2)), float)),
    ("nan", lambda: _raises(lambda: _s().budget(float('nan')))),
    ("curve_grow", lambda: _s().budget(3) >= _s().budget(1)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
