from collections import deque
from dataclasses import dataclass


@dataclass
class Request:
    key: str
    arrival: int
    region: str
    cost: int = 1
    offset: float = 0.0     # when inside its arrival tick it showed up (0..1)


class SimServer:
    """A server with fixed capacity per tick and a bounded queue.

    Requests over the queue limit are rejected. Requests that wait longer
    than `timeout_ticks` fail. Both count as failed purchases.
    """

    def __init__(self, name: str, capacity: int, queue_limit: int, timeout_ticks: int):
        self.name = name
        self.capacity = capacity
        self.queue_limit = queue_limit
        self.timeout_ticks = timeout_ticks
        self.queue: deque[Request] = deque()

    def offer(self, req: Request) -> bool:
        if len(self.queue) >= self.queue_limit:
            return False
        self.queue.append(req)
        return True

    def step(self, tick: int, reserved: float = 0) -> dict:
        """`reserved` capacity is taken away first (e.g. copying keys to another server).

        `waits` are (ticks, key) pairs: time in the queue plus the time to handle the
        request itself, never less than the handling time of one purchase.
        """
        eff = self.capacity - min(reserved, self.capacity)
        budget = eff
        served = 0
        timed_out = 0
        waits: list[tuple[float, str]] = []
        while self.queue:
            head = self.queue[0]
            if tick - head.arrival > self.timeout_ticks:
                self.queue.popleft()
                timed_out += 1
                continue
            if budget <= 0:
                break
            self.queue.popleft()
            budget -= head.cost
            served += 1
            finished_at = (eff - budget) / eff          # fraction of this tick
            waits.append((max(1 / eff, (tick - head.arrival) + finished_at - head.offset), head.key))
        used = self.capacity - max(budget, 0)
        return {"served": served, "timed_out": timed_out, "used": used, "waits": waits}
