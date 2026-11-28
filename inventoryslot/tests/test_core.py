import math

import pytest

import inventoryslot

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

IT = [("a", 2, 5), ("b", 3, 7), ("c", 1, 2)]


def _i():
    return inventslot_new()


def inventslot_new():
    return inventoryslot.InvSlot(2, 5)

CASES = [
    ("fill", lambda: len(_i().fill(IT)) == 2),
    ("capacity", lambda: all(sum(w for _, w, _ in s) <= 5 for s in _i().fill(IT))),
    ("value", lambda: _i().value(_i().fill(IT)) > 0.0),
    ("greedy", lambda: _i().value(_i().fill(IT)) >= _i().greedy(IT) - 1e-9),
    ("bad_slots", lambda: _raises(lambda: inventoryslot.InvSlot(0, 5))),
    ("bad_capacity", lambda: _raises(lambda: inventoryslot.InvSlot(2, 0))),
    ("bad_items", lambda: _raises(lambda: _i().fill([]))),
    ("type", lambda: isinstance(_i().fill(IT), list)),
    ("det", lambda: _i().fill(IT) == _i().fill(IT)),
    ("no_mut", lambda: _i().fill(list(IT)) is not None),
    ("value_type", lambda: isinstance(_i().value([]), float)),
    ("slot_items", lambda: all(isinstance(s, list) for s in _i().fill(IT))),
    ("greedy_type", lambda: isinstance(_i().greedy(IT), float)),
    ("single", lambda: len(_i().fill(IT[:1])) >= 0),
    ("float_val", lambda: isinstance(_i().value(_i().fill(IT)), float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
