from core.base import Partitioner
from core.hashing import stable_hash


class ModuloPartitioner(Partitioner):
    """owner = servers[hash(key) % N]. Simple, but N changing remaps most keys."""

    def __init__(self, servers: list[str]):
        if not servers:
            raise ValueError("need at least one server")
        self._servers = list(servers)

    def get_server(self, key: str) -> str:
        return self._servers[stable_hash(key) % len(self._servers)]

    def add_server(self, name: str) -> None:
        if name in self._servers:
            raise ValueError(f"{name} already exists")
        self._servers.append(name)

    def remove_server(self, name: str) -> None:
        if len(self._servers) == 1:
            raise ValueError("cannot remove the last server")
        self._servers.remove(name)

    @property
    def servers(self) -> list[str]:
        return list(self._servers)
