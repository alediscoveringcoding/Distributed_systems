from core.base import Partitioner


class ConsistentHashRing(Partitioner):
    """Stage 1 (1 point per server) and Stage 2 (vnodes parameter).

    Not implemented yet. See IMPLEMENTATION_PLAN.md.
    """

    def __init__(self, servers: list[str], vnodes: int = 1):
        raise NotImplementedError("ConsistentHashRing is built in Stage 1")

    def get_server(self, key: str) -> str:
        raise NotImplementedError

    def add_server(self, name: str) -> None:
        raise NotImplementedError

    def remove_server(self, name: str) -> None:
        raise NotImplementedError

    @property
    def servers(self) -> list[str]:
        raise NotImplementedError
