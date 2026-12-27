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
