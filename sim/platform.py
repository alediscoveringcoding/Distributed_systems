from core.base import Partitioner
from core.metrics import keys_moved, ownership
from sim.server import Request, SimServer


class Platform:
    """One ticketing platform: a partitioner routing purchases to simulated servers."""

    def __init__(self, label: str, partitioner: Partitioner, capacity: int,
                 queue_limit: int, timeout_ticks: int,
                 cold_multiplier: int, cold_ticks: int):
        self.label = label
        self.partitioner = partitioner
        self.capacity = capacity
        self.queue_limit = queue_limit
        self.timeout_ticks = timeout_ticks
        self.cold_multiplier = cold_multiplier
        self.cold_ticks = cold_ticks
        self.servers = {n: self._new_server(n) for n in partitioner.servers}
        self.cold_until: dict[str, int] = {}
        self.sold = 0
        self.failed = 0
        self.keys_moved: float | None = None

    def _new_server(self, name: str) -> SimServer:
        return SimServer(name, self.capacity, self.queue_limit, self.timeout_ticks)

    def add_server(self, tick: int, name: str, keys: list[str]) -> None:
        before = ownership(self.partitioner, keys)
        self.partitioner.add_server(name)
        self.servers[name] = self._new_server(name)
        after = ownership(self.partitioner, keys)
        for k in keys:
            if before[k] != after[k]:
                self.cold_until[k] = tick + self.cold_ticks
        self.keys_moved = keys_moved(before, after)

    def step(self, tick: int, requests: list[tuple[str, str]]) -> dict:
        stats = {n: {"arrived": 0, "rejected": 0} for n in self.servers}
        for key, region in requests:
            name = self.partitioner.get_server(key)
            cost = self.cold_multiplier if tick < self.cold_until.get(key, -1) else 1
            stats[name]["arrived"] += 1
            if not self.servers[name].offer(Request(key, tick, region, cost)):
                stats[name]["rejected"] += 1
                self.failed += 1
        waits: list[int] = []
        out = {}
        for name, server in self.servers.items():
            res = server.step(tick)
            self.sold += res["served"]
            self.failed += res["timed_out"]
            waits.extend(res["waits"])
            out[name] = {
                "arrived": stats[name]["arrived"],
                "served": res["served"],
                "rejected": stats[name]["rejected"],
                "timed_out": res["timed_out"],
                "used": res["used"],
                "queue": len(server.queue),
            }
        return {"servers": out, "waits": waits}
