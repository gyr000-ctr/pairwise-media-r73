import math

import pytest

import craftqueue

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _c():
    return craftqueue.CraftQueue(3)

CASES = [
    ("add", lambda: isinstance(_c().add('a', 1.0, {'wood': 5}), bool)),
    ("tick", lambda: isinstance(_c().tick(0.5), list)),
    ("done", lambda: (lambda c: (c.add('a', 0.1, {'w': 1}), c.tick(0.2), c.done())[2] == ['a'])(_c())),
    ("capacity", lambda: (lambda c: [c.add(str(i), 1.0, {}) for i in range(5)] and c.size() <= 3)(_c())),
    ("cancel", lambda: (lambda c: (c.add('a', 1.0, {'w': 4}), c.tick(0.5), c.cancel('a'), c.refund('a'))[3] <= 4)(_c())),
    ("bad_slots", lambda: _raises(lambda: craftqueue.CraftQueue(0))),
    ("bad_dur", lambda: _raises(lambda: _c().add('a', 0.0, {}))),
    ("bad_cost", lambda: _raises(lambda: _c().add('a', 1.0, {'w': -1}))),
    ("type", lambda: isinstance(_c().tick(0.1), list)),
    ("det", lambda: (lambda c: (c.add('a', 1.0, {}), c.size())[1])(_c()) == (lambda c: (c.add('a', 1.0, {}), c.size())[1])(_c())),
    ("no_mut", lambda: _c().tick(0.1) is not None),
    ("size_type", lambda: isinstance(_c().size(), int)),
    ("refund_type", lambda: (lambda c: (c.add('a', 1.0, {'w': 2}), c.cancel('a'), isinstance(c.refund('a'), int))[2])(_c())),
    ("done_type", lambda: isinstance(_c().done(), list)),
    ("bad_cancel", lambda: _raises(lambda: _c().cancel('zz'))),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
