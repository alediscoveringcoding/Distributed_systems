from abc import ABC, abstractmethod


class Partitioner(ABC):
    """Every partitioning strategy exposes exactly this interface."""

    @abstractmethod
    def get_server(self, key: str) -> str:
        """Name of the server that owns this key."""

    @abstractmethod
    def add_server(self, name: str) -> None:
        ...

    @abstractmethod
    def remove_server(self, name: str) -> None:
        ...

    @property
    @abstractmethod
    def servers(self) -> list[str]:
        ...
