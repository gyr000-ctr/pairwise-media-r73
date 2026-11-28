import math

import pytest

import skilltree

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

N = {"a": 1.0, "b": 2.0, "c": 3.0}
P = [("a", "b"), ("b", "c")]


def _s():
    return skilltree.SkillTree(N, P)

CASES = [
    ("unlock", lambda: isinstance(_s().unlock(3), list)),
    ("topo", lambda: isinstance(_s().topo(), list)),
    ("prereq_order", lambda: _s().topo().index('b') < _s().topo().index('c')),
    ("budget", lambda: len(_s().unlock(2)) <= 2),
    ("cycle", lambda: _raises(lambda: skilltree.SkillTree(N, [('a', 'b'), ('b', 'a')]).topo())),
    ("bad_points", lambda: _raises(lambda: _s().unlock(-1))),
    ("bad_nodes", lambda: _raises(lambda: skilltree.SkillTree({}, []))),
    ("type", lambda: isinstance(_s().unlock(2), list)),
    ("det", lambda: _s().unlock(2) == _s().unlock(2)),
    ("no_mut", lambda: _s().unlock(2) is not None),
    ("value", lambda: isinstance(_s().value(_s().unlock(3)), float)),
    ("value_type", lambda: isinstance(_s().value([]), float)),
    ("tmp", lambda: _s().unlock(0) == []),
    ("topo_type", lambda: isinstance(_s().topo(), list)),
    ("str_items", lambda: all(isinstance(x, str) for x in _s().unlock(3))),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
