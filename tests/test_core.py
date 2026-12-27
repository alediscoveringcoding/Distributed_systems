import os
import random
import subprocess
import sys

import pytest

from core.hashing import stable_hash
from core.metrics import cv, imbalance, keys_moved, ownership, percentile
from core.modulo import ModuloPartitioner
from traffic.generator import hot_key, mixture, uniform

KEYS = [f"concert_{i}" for i in range(10_000)]


def test_stable_hash_same_across_processes():
    code = "from core.hashing import stable_hash; print(stable_hash('concert_0'))"
    outs = []
    for seed in ("1", "2"):
        env = dict(os.environ, PYTHONHASHSEED=seed)
        res = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env)
        outs.append(res.stdout.strip())
    assert outs[0] == outs[1] == str(stable_hash("concert_0"))


def test_modulo_deterministic_and_covers_all_servers():
    p = ModuloPartitioner(["S1", "S2", "S3"])
    assert all(p.get_server(k) == p.get_server(k) for k in KEYS[:100])
    owners = {p.get_server(k) for k in KEYS}
    assert owners == {"S1", "S2", "S3"}


def test_modulo_balance_on_fixed_cluster():
    p = ModuloPartitioner(["S1", "S2", "S3"])
    counts = {}
    for k in KEYS:
        counts[p.get_server(k)] = counts.get(p.get_server(k), 0) + 1
    assert imbalance(counts.values()) < 1.05


def test_modulo_moves_most_keys_when_adding_a_server():
    p = ModuloPartitioner(["S1", "S2", "S3"])
    before = ownership(p, KEYS)
    p.add_server("S4")
    after = ownership(p, KEYS)
    assert 0.70 < keys_moved(before, after) < 0.80


def test_modulo_add_remove_errors():
    p = ModuloPartitioner(["S1"])
    with pytest.raises(ValueError):
        p.add_server("S1")
    with pytest.raises(ValueError):
        p.remove_server("S1")
    with pytest.raises(ValueError):
        ModuloPartitioner([])


def test_metrics():
    assert imbalance([10, 10, 10]) == 1.0
    assert imbalance([30, 0, 0]) == 3.0
    assert imbalance([]) == 1.0
    assert cv([5, 5, 5]) == 0.0
    assert cv([0, 10]) == pytest.approx(1.0)
    assert percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 95) == 10
    assert percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 50) == 5
    assert percentile([], 95) == 0.0
    assert keys_moved({"a": "x", "b": "x"}, {"a": "x", "b": "y"}) == 0.5


def test_traffic_helpers():
    rng = random.Random(1)
    picks = [hot_key(KEYS, "concert_0", 0.7, rng) for _ in range(20_000)]
    share = picks.count("concert_0") / len(picks)
    assert 0.69 < share < 0.72
    assert uniform(["a"], rng) == "a"
    m = [mixture([(1, ["a"]), (3, ["b"])], rng) for _ in range(10_000)]
    assert 0.72 < m.count("b") / len(m) < 0.78


def test_hist_percentile_matches_the_list_version():
    from collections import Counter
    from core.metrics import hist_percentile
    values = [1, 1, 2, 3, 3, 3, 7, 9, 9, 10]
    h = Counter(values)
    for p in (1, 50, 90, 95, 100):
        assert hist_percentile(h, p) == percentile(values, p)
    assert hist_percentile({}, 95) == 0
