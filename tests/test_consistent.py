import pytest

from core.consistent import ConsistentHashRing
from core.hashing import stable_hash
from core.metrics import imbalance, keys_moved, ownership

KEYS = [f"concert_{i}" for i in range(10_000)]


def counts(p, keys=KEYS):
    c = {s: 0 for s in p.servers}
    for k in keys:
        c[p.get_server(k)] += 1
    return c


def test_deterministic_and_covers_all_servers():
    a = ConsistentHashRing(["S1", "S2", "S3"], vnodes=10)
    b = ConsistentHashRing(["S1", "S2", "S3"], vnodes=10)
    assert all(a.get_server(k) == b.get_server(k) for k in KEYS[:500])
    assert set(counts(a).values()) != {0}
    assert all(v > 0 for v in counts(a).values())


def test_ring_wraps_around():
    ring = ConsistentHashRing(["S1", "S2", "S3"])
    last_point = ring._points[-1]
    beyond = [k for k in KEYS if stable_hash(k) > last_point]
    assert beyond, "need at least one key past the last ring point"
    assert all(ring.get_server(k) == ring._owners[0] for k in beyond)


def test_key_exactly_on_a_point_belongs_to_that_point(monkeypatch):
    ring = ConsistentHashRing(["S1", "S2", "S3"])
    point, owner = ring._points[1], ring._owners[1]
    monkeypatch.setattr("core.consistent.stable_hash", lambda key: point)
    assert ring.get_server("anything") == owner


@pytest.mark.parametrize("vnodes", [1, 10, 100])
def test_adding_a_server_only_moves_keys_to_the_new_server(vnodes):
    ring = ConsistentHashRing(["S1", "S2", "S3"], vnodes=vnodes)
    before = ownership(ring, KEYS)
    ring.add_server("S4")
    after = ownership(ring, KEYS)
    for k in KEYS:
        if before[k] != after[k]:
            assert after[k] == "S4"


@pytest.mark.parametrize("vnodes", [1, 10, 100])
def test_removing_a_server_only_moves_its_own_keys(vnodes):
    ring = ConsistentHashRing(["S1", "S2", "S3", "S4"], vnodes=vnodes)
    before = ownership(ring, KEYS)
    ring.remove_server("S4")
    after = ownership(ring, KEYS)
    for k in KEYS:
        if before[k] != "S4":
            assert after[k] == before[k]
        else:
            assert after[k] != "S4"


def test_add_then_remove_restores_the_original_mapping():
    ring = ConsistentHashRing(["S1", "S2", "S3"], vnodes=10)
    before = ownership(ring, KEYS)
    ring.add_server("S4")
    ring.remove_server("S4")
    assert ownership(ring, KEYS) == before


def test_more_vnodes_balance_better_on_average():
    def avg_imbalance(vnodes):
        vals = []
        for run in range(20):
            names = [f"S{i}-r{run}" for i in range(3)]
            vals.append(imbalance(counts(ConsistentHashRing(names, vnodes), KEYS).values()))
        return sum(vals) / len(vals)

    assert avg_imbalance(100) < avg_imbalance(1)
    assert avg_imbalance(100) < 1.15


def test_keys_moved_3_to_4_is_about_a_quarter_with_vnodes():
    moved = []
    for run in range(20):
        names = [f"S{i}-r{run}" for i in range(3)]
        ring = ConsistentHashRing(names, vnodes=100)
        before = ownership(ring, KEYS)
        ring.add_server(f"S3-r{run}")
        moved.append(keys_moved(before, ownership(ring, KEYS)))
    assert 0.20 < sum(moved) / len(moved) < 0.30


def test_errors():
    with pytest.raises(ValueError):
        ConsistentHashRing([])
    with pytest.raises(ValueError):
        ConsistentHashRing(["S1"], vnodes=0)
    ring = ConsistentHashRing(["S1", "S2"])
    with pytest.raises(ValueError):
        ring.add_server("S1")
    with pytest.raises(ValueError):
        ring.remove_server("nope")
    ring.remove_server("S2")
    with pytest.raises(ValueError):
        ring.remove_server("S1")
