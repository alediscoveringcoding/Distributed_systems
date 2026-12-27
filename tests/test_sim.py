from sim.run import simulate
from sim.scenario import Act, Config
from sim.server import Request, SimServer


def test_server_serves_up_to_capacity_and_queues_the_rest():
    s = SimServer("S1", capacity=10, queue_limit=100, timeout_ticks=5)
    for _ in range(25):
        assert s.offer(Request("k", 0, "EU"))
    res = s.step(0)
    assert res["served"] == 10 and len(s.queue) == 15


def test_server_rejects_over_queue_limit():
    s = SimServer("S1", capacity=10, queue_limit=3, timeout_ticks=5)
    results = [s.offer(Request("k", 0, "EU")) for _ in range(5)]
    assert results == [True, True, True, False, False]


def test_server_times_out_old_requests():
    s = SimServer("S1", capacity=1, queue_limit=100, timeout_ticks=2)
    for _ in range(10):
        s.offer(Request("k", 0, "EU"))
    s.step(0)
    res = s.step(5)
    assert res["timed_out"] == 9 and res["served"] == 0


def test_request_cost_uses_more_capacity():
    s = SimServer("S1", capacity=9, queue_limit=100, timeout_ticks=50)
    for _ in range(9):
        s.offer(Request("k", 0, "EU", cost=3))
    assert s.step(0)["served"] == 3


SMALL = Config(
    acts=[Act("a", 0, 100, 300, 0.3, 0.0), Act("b", 100, 300, 2400, 0.5, 0.35)],
    scale_out_tick=100,
)


def test_accounting_is_consistent():
    r = simulate("modulo", SMALL)
    last = r["frames"][-1]["left"]
    assert last["sold"] > 0
    for f in r["frames"]:
        assert 0.0 <= f["left"]["success"] <= 1.0


def test_same_seed_is_deterministic_and_modulo_sides_match():
    a = simulate("modulo", SMALL)
    b = simulate("modulo", SMALL)
    assert a == b
    assert a["frames"][-1]["left"]["sold"] == a["frames"][-1]["right"]["sold"]
    assert a["frames"][-1]["left"]["failed"] == a["frames"][-1]["right"]["failed"]


def test_reserved_capacity_is_taken_first():
    s = SimServer("S1", capacity=100, queue_limit=500, timeout_ticks=50)
    for _ in range(100):
        s.offer(Request("k", 0, "EU"))
    res = s.step(0, reserved=60)
    assert res["served"] == 40 and res["used"] == 100


def test_scale_out_charges_copy_work_on_both_servers():
    from core.modulo import ModuloPartitioner
    from sim.platform import Platform
    keys = [f"k{i}" for i in range(200)]
    p = Platform("x", ModuloPartitioner(["S1", "S2", "S3"]), 100, 300, 10, copy_cost=10, migration_ticks=50)
    p.add_server(0, "S4", keys)
    moved = round(p.keys_moved * len(keys))
    assert p.migration_units == moved * 2 * 10
    assert p.migration_left == 50
    assert sum(p.migration.values()) * 50 == p.migration_units


def test_scale_out_records_keys_moved():
    r = simulate("modulo", SMALL)
    km = r["frames"][-1]["left"]["keys_moved"]
    assert 0.70 < km < 0.80


def _platform(kind):
    from core.consistent import ConsistentHashRing
    from core.modulo import ModuloPartitioner
    from sim.platform import Platform
    names = ["S1", "S2", "S3", "S4"]
    part = ModuloPartitioner(names) if kind == "modulo" else ConsistentHashRing(names, vnodes=100)
    return Platform("x", part, 100, 300, 10, copy_cost=10, migration_ticks=50), part


def test_crash_loses_the_queue_and_counts_it_as_failed():
    keys = [f"k{i}" for i in range(200)]
    p, _ = _platform("modulo")
    for _ in range(5):
        p.servers["S2"].offer(Request("k", 0, "EU"))
    lost = p.remove_server(0, "S2", keys)
    assert lost == 5 and p.failed == 5 and "S2" not in p.servers


def test_crash_with_consistent_hashing_only_moves_the_dead_servers_keys():
    keys = [f"k{i}" for i in range(2000)]
    p, part = _platform("consistent")
    owned_by_dead = sum(1 for k in keys if part.get_server(k) == "S2")
    p.remove_server(0, "S2", keys)
    assert round(p.keys_moved * len(keys)) == owned_by_dead
    # the dead server cannot send, so only receivers pay for the copy
    assert p.migration_units == owned_by_dead * 10


def test_crash_with_modulo_moves_most_keys_and_survivors_pay_on_both_sides():
    keys = [f"k{i}" for i in range(2000)]
    p, _ = _platform("modulo")
    p.remove_server(0, "S2", keys)
    assert 0.65 < p.keys_moved < 0.80
    assert "S2" not in p.migration
