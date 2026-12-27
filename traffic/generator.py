import random
from typing import Sequence


def uniform(keys: Sequence[str], rng: random.Random) -> str:
    return keys[rng.randrange(len(keys))]


def hot_key(keys: Sequence[str], hot: str, share: float, rng: random.Random) -> str:
    """`share` of requests go to `hot`, the rest are uniform over keys."""
    if rng.random() < share:
        return hot
    return uniform(keys, rng)


def mixture(groups: list[tuple[float, Sequence[str]]], rng: random.Random) -> str:
    """Pick a group by weight, then a key uniformly inside it."""
    total = sum(w for w, _ in groups)
    r = rng.random() * total
    for weight, keys in groups:
        if r < weight:
            return uniform(keys, rng)
        r -= weight
    return uniform(groups[-1][1], rng)
