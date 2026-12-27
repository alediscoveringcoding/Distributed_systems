import math
from typing import Iterable

from core.base import Partitioner


def imbalance(loads: Iterable[float]) -> float:
    """max load / average load. 1.0 is perfect."""
    loads = list(loads)
    total = sum(loads)
    if not loads or total == 0:
        return 1.0
    return max(loads) / (total / len(loads))


def cv(loads: Iterable[float]) -> float:
    """Coefficient of variation: standard deviation / mean."""
    loads = list(loads)
    if not loads:
        return 0.0
    mean = sum(loads) / len(loads)
    if mean == 0:
        return 0.0
    var = sum((x - mean) ** 2 for x in loads) / len(loads)
    return math.sqrt(var) / mean


def percentile(values: Iterable[float], p: float) -> float:
    """Nearest-rank percentile, p in 0..100."""
    s = sorted(values)
    if not s:
        return 0.0
    rank = max(1, math.ceil(p / 100 * len(s)))
    return s[rank - 1]


def hist_percentile(hist: dict[int, int], p: float) -> int:
    """Nearest-rank percentile of a histogram {value: count}."""
    total = sum(hist.values())
    if not total:
        return 0
    rank = max(1, math.ceil(p / 100 * total))
    seen = 0
    for value in sorted(hist):
        seen += hist[value]
        if seen >= rank:
            return value
    return max(hist)


def ownership(partitioner: Partitioner, keys: Iterable[str]) -> dict[str, str]:
    """Snapshot of which server owns each key right now."""
    return {k: partitioner.get_server(k) for k in keys}


def keys_moved(before: dict[str, str], after: dict[str, str]) -> float:
    """Fraction (0..1) of keys whose owner changed between two snapshots."""
    if not before:
        return 0.0
    moved = sum(1 for k, owner in before.items() if after[k] != owner)
    return moved / len(before)
