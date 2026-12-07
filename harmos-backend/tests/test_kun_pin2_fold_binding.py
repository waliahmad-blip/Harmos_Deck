"""PIN 2 — folded-accumulator binding regression tests.

Encodes the empirical mutation matrix: every corruption of the supplied
accumulator that preserves the tip must be rejected by
verify_folded_accumulator, because the default fold is a deterministic
(digest-seeded) function of the link chain.
"""
import copy
import secrets

from harmos.lib.kun import integration as I


def _make_acc():
    n = 6
    links = [(i + 1).to_bytes(4, "little") for i in range(n)]
    acc = I.Accumulator(count=n, links=list(links), tip=links[-1])
    assert I.verify_flat_accumulator(acc)
    return acc


def test_fold_is_deterministic_by_default():
    acc = _make_acc()
    assert I.fold_accumulator(acc) == I.fold_accumulator(acc)


def test_honest_fold_binds_supplied_accumulator():
    acc = _make_acc()
    folded = I.fold_accumulator(acc)
    assert I.verify_folded_accumulator(folded, acc)


def test_pin2_changed_link0_same_tip_rejected():
    acc = _make_acc()
    folded = I.fold_accumulator(acc)
    bad = copy.deepcopy(acc)
    bad.links[0] = bytes(b ^ 0xFF for b in bad.links[0])
    assert not I.verify_folded_accumulator(folded, bad)


def test_pin2_reordered_middle_links_rejected():
    acc = _make_acc()
    folded = I.fold_accumulator(acc)
    bad = copy.deepcopy(acc)
    bad.links[1], bad.links[2] = bad.links[2], bad.links[1]
    assert not I.verify_folded_accumulator(folded, bad)


def test_pin2_appended_junk_link_retipped_rejected():
    acc = _make_acc()
    folded = I.fold_accumulator(acc)
    bad = copy.deepcopy(acc)
    junk = secrets.token_bytes(4)
    bad.links.append(junk)
    bad.tip = junk
    bad.count += 1
    assert not I.verify_folded_accumulator(folded, bad)
