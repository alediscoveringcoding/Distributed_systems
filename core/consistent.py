from bisect import bisect_left

from core.base import Partitioner
from core.hashing import stable_hash


class ConsistentHashRing(Partitioner):
    """Hash ring. Each server owns `vnodes` points on a 2^64 ring.

    A key belongs to the first point at or after its own hash, going clockwise.
    Past the last point the ring wraps around to the first one.

    vnodes=1 is plain consistent hashing (Stage 1).
    More vnodes per server even out the arcs (Stage 2).
    """

    def __init__(self, servers: list[str], vnodes: int = 1):
        if not servers:
            raise ValueError("need at least one server")
        if vnodes < 1:
            raise ValueError("vnodes must be at least 1")
        self.vnodes = vnodes
        self._servers: list[str] = []
        self._points: list[int] = []      # sorted ring positions
        self._owners: list[str] = []      # _owners[i] owns _points[i]
        for name in servers:
            self.add_server(name)

    def _positions(self, name: str) -> list[int]:
        return [stable_hash(f"{name}#{i}") for i in range(self.vnodes)]

    def get_server(self, key: str) -> str:
        idx = bisect_left(self._points, stable_hash(key))
        return self._owners[idx % len(self._points)]

    def add_server(self, name: str) -> None:
        if name in self._servers:
            raise ValueError(f"{name} already exists")
        self._servers.append(name)
        pairs = sorted(zip(self._points + self._positions(name),
                           self._owners + [name] * self.vnodes))
        self._points = [p for p, _ in pairs]
        self._owners = [o for _, o in pairs]

    def remove_server(self, name: str) -> None:
        if name not in self._servers:
            raise ValueError(f"{name} does not exist")
        if len(self._servers) == 1:
            raise ValueError("cannot remove the last server")
        self._servers.remove(name)
        kept = [(p, o) for p, o in zip(self._points, self._owners) if o != name]
        self._points = [p for p, _ in kept]
        self._owners = [o for _, o in kept]

    @property
    def servers(self) -> list[str]:
        return list(self._servers)
