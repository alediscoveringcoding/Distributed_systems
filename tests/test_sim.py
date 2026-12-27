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


def test_cold_request_costs_more_capacity():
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


def test_scale_out_records_keys_moved():
    r = simulate("modulo", SMALL)
    km = r["frames"][-1]["left"]["keys_moved"]
    assert 0.70 < km < 0.80
