"""The 4 acts and every tunable number of the simulation, in one place.

Virtual time: 1 tick = 100 ms. 4800 ticks = 8 simulated minutes.
Capacity per server = 100 purchases per tick = 1,000 per second.
"""
import math
import random
from dataclasses import dataclass, field

from traffic.generator import mixture

HOT = "concert_0"                                         # opening night of the tour
TOUR = [f"concert_{i}" for i in range(1, 40)]             # rest of the tour
BACKGROUND = [f"other_{i}" for i in range(960)]           # every other show on the platform
ALL_KEYS = [HOT] + TOUR + BACKGROUND                      # 1,000 keys

REGIONS = {"EU": 0.30, "NA": 0.30, "ASIA": 0.25, "SA": 0.08, "OCE": 0.07}


@dataclass(frozen=True)
class Act:
    name: str
    start: int          # tick, inclusive
    end: int            # tick, exclusive
    rps: int            # total purchases per second, all regions
    hot_share: float    # share of requests for the opening night
    tour_share: float   # share for the other 39 tour shows (rest goes to background shows)


ACTS = [
    Act("Small concert", 0, 600, 300, 0.30, 0.00),
    Act("Tour announced", 600, 1800, 2400, 0.50, 0.35),
    Act("Scale out", 1800, 2400, 2400, 0.50, 0.35),
    Act("Sale continues", 2400, 3600, 2400, 0.50, 0.35),
    Act("A server crashes", 3600, 4800, 2400, 0.50, 0.35),
]


@dataclass
class Config:
    seed: int = 7                    # demo run: closest to the 10-run average (see README)
    name_suffix: str = "-7"          # added to server names inside the ring, hidden on the page
    tick_ms: int = 100
    window: int = 5                  # ticks per frame written to run.json
    servers: tuple = ("S1", "S2", "S3")
    new_server: str = "S4"
    scale_out_tick: int = 1800       # start of act 3
    crash_tick: int = 3600           # start of act 5: one server is removed
    crash_server: str = "S2"
    capacity: int = 100              # purchases per tick per server
    queue_limit: int = 300
    timeout_ticks: int = 10          # 1 second
    copy_cost: int = 25              # capacity units to copy one moved key (paid by sender and receiver)
    migration_ticks: int = 100       # the copying is spread over 10 seconds
    acts: list = field(default_factory=lambda: list(ACTS))

    @property
    def total_ticks(self) -> int:
        return self.acts[-1].end


def act_index(cfg: Config, tick: int) -> int:
    for i, act in enumerate(cfg.acts):
        if act.start <= tick < act.end:
            return i
    return len(cfg.acts) - 1


def arrivals(rng: random.Random, rps: int, tick_ms: int) -> int:
    mean = rps * tick_ms / 1000
    return max(0, round(rng.gauss(mean, math.sqrt(mean))))


def requests_for_tick(cfg: Config, tick: int, rng: random.Random) -> list[tuple[str, str]]:
    """The (key, region) of every purchase attempted in this tick."""
    act = cfg.acts[act_index(cfg, tick)]
    groups = [
        (act.hot_share, [HOT]),
        (act.tour_share, TOUR),
        (1 - act.hot_share - act.tour_share, BACKGROUND),
    ]
    groups = [(w, k) for w, k in groups if w > 0]
    region_names = list(REGIONS)
    region_weights = list(REGIONS.values())
    out = []
    for _ in range(arrivals(rng, act.rps, cfg.tick_ms)):
        key = mixture(groups, rng)
        region = rng.choices(region_names, region_weights)[0]
        out.append((key, region))
    return out
