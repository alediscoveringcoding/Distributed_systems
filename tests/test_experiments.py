from experiments import exp1_partitioning as e1
from experiments import exp2_vnodes as e2


def test_exp1_run_once_accounts_for_every_key():
    for label in e1.CONFIGS:
        r = e1.run_once(label, 0)
        assert sum(r["per_server"].values()) == e1.N_KEYS
        assert 0.0 <= r["moved_3to4"] <= 1.0
        assert r["moved_3to4"] == r["moved_4to3"]


def test_exp2_run_once_accounts_for_every_key():
    for vnodes in (1, 10):
        r = e2.run_once(vnodes, 0)
        assert sum(r["per_server"].values()) == e2.N_KEYS
        assert r["imbalance"] >= 1.0


def test_exp2_more_vnodes_means_less_imbalance_on_average():
    def avg(v):
        return sum(e2.run_once(v, r)["imbalance"] for r in range(8)) / 8
    assert avg(100) < avg(1)


def test_exp3_modulo_moves_n_over_n_plus_one_and_ring_about_one_over():
    from experiments import exp3_growth as e3
    modulo = e3.grow_once("modulo", 0)
    ring = e3.grow_once("consistent (100 vnodes)", 0)
    assert len(modulo) == len(ring) == e3.END - e3.START
    for n, m in zip(range(e3.START, e3.END), modulo):
        assert abs(m - n / (n + 1)) < 0.03
    assert sum(ring) < sum(modulo) / 3


def test_exp4_representative_seed_is_the_one_closest_to_the_average():
    from experiments.exp4_study import representative_seed
    flat = [1.0, 0.7, 0.7, 0.8, 0.7]
    per_seed = {k: {1: flat, 2: [1.0, 0.6, 0.6, 0.7, 0.6], 3: [1.0, 0.8, 0.8, 0.9, 0.8]}
                for k in ("modulo", "consistent", "consistent_vnodes")}
    assert representative_seed(per_seed) == 1             # seed 1 is the middle one
