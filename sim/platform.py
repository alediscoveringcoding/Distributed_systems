from core.base import Partitioner
from core.metrics import keys_moved, ownership
from sim.server import Request, SimServer


class Platform:
    """One ticketing platform: a partitioner routing purchases to simulated servers."""

    def __init__(self, label: str, partitioner: Partitioner, capacity: int,
                 queue_limit: int, timeout_ticks: int,
                 copy_cost: int, migration_ticks: int):
        self.label = label
        self.partitioner = partitioner
        self.capacity = capacity
        self.queue_limit = queue_limit
        self.timeout_ticks = timeout_ticks
        self.copy_cost = copy_cost
        self.migration_ticks = migration_ticks
        self.servers = {n: self._new_server(n) for n in partitioner.servers}
        self.migration: dict[str, float] = {}     # capacity units per tick, per server
        self.migration_left = 0                   # ticks of copying still to do
        self.migration_units = 0.0                # total copying work, for reporting and tests
        self.sold = 0
        self.failed = 0
        self.keys_moved: float | None = None

    def _new_server(self, name: str) -> SimServer:
        return SimServer(name, self.capacity, self.queue_limit, self.timeout_ticks)

    def _start_migration(self, before: dict, after: dict, keys: list[str],
                         dead: str | None = None) -> None:
        """Every key that changes owner is copied: `copy_cost` capacity on the new owner,
        and on the old owner too unless the old owner is dead."""
        work = {n: 0.0 for n in self.servers}
        for k in keys:
            if before[k] != after[k]:
                if before[k] != dead:
                    work[before[k]] += self.copy_cost
                work[after[k]] += self.copy_cost
        self.migration = {n: w / self.migration_ticks for n, w in work.items()}
        self.migration_left = self.migration_ticks
        self.migration_units = sum(work.values())
        self.keys_moved = keys_moved(before, after)

    def add_server(self, tick: int, name: str, keys: list[str]) -> None:
        before = ownership(self.partitioner, keys)
        self.partitioner.add_server(name)
        self.servers[name] = self._new_server(name)
        self._start_migration(before, ownership(self.partitioner, keys), keys)

    def remove_server(self, tick: int, name: str, keys: list[str]) -> int:
        """A server crashes. Its queue is lost (returned, and counted as failed)."""
        before = ownership(self.partitioner, keys)
        dead = self.servers.pop(name)
        lost = len(dead.queue)
        self.failed += lost
        self.partitioner.remove_server(name)
        self._start_migration(before, ownership(self.partitioner, keys), keys, dead=name)
        return lost

    def step(self, tick: int, requests: list[tuple[str, str]]) -> dict:
        stats = {n: {"arrived": 0, "rejected": 0} for n in self.servers}
        n = max(len(requests), 1)
        for idx, (key, region) in enumerate(requests):
            name = self.partitioner.get_server(key)
            stats[name]["arrived"] += 1
            if not self.servers[name].offer(Request(key, tick, region, offset=(idx + 0.5) / n)):
                stats[name]["rejected"] += 1
                self.failed += 1
        waits: list[tuple[float, str]] = []
        out = {}
        for name, server in self.servers.items():
            reserved = self.migration.get(name, 0.0) if self.migration_left > 0 else 0.0
            res = server.step(tick, reserved)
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
        if self.migration_left > 0:
            self.migration_left -= 1
        return {"servers": out, "waits": waits}
