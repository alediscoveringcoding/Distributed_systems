import hashlib


def stable_hash(key: str) -> int:
    """Same value in every process and on every machine.

    Python's built-in hash() is randomized per process for strings,
    so it must never be used for partitioning.
    """
    digest = hashlib.md5(key.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")
