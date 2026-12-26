"""Recursion gate (KUN-FL L3).

The lifted v4 value is an F_{p^34} element (34 coefficients); the recursion
witness layout holds 11 coefficients per value. Until the layout is widened
the gate must refuse, loudly, rather than dying inside int() on a tuple.
"""
from harmos.lib.kun import batched_r1cs as br


class _Lvl:
    def __init__(self, values):
        self.values = values


class _Q:
    def __init__(self, levels, last_level, terminal_values):
        self.idx0 = 0
        self.levels = levels
        self.last_level = last_level
        self.terminal_values = terminal_values


def test_the_gate_refuses_a_lifted_element():
    q = _Q([_Lvl([tuple([1] * 34)])], [], [])
    try:
        br._gate_lifted(q)
    except NotImplementedError as e:
        assert "recursion gate" in str(e)
        return
    raise AssertionError("the gate did not refuse a 34-coefficient element")


def test_the_gate_refuses_a_lifted_terminal_value():
    q = _Q([], [], [tuple([2] * 34)])
    try:
        br._gate_lifted(q)
    except NotImplementedError:
        return
    raise AssertionError("the gate did not refuse a lifted terminal value")


def test_the_gate_does_not_fire_on_base_field_ints():
    q = _Q([_Lvl([1, 2, 3])], [4, 5], [6])
    br._gate_lifted(q)
