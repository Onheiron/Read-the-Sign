"""Deterministic random streams derived from a seed.

Every generator gets its own named stream, so adding a draw in one system
never shifts the numbers another system sees. The same seed and the same
name always give the same sequence.
"""

from __future__ import annotations

import hashlib
import random
import secrets

from . import marks

MAX_SEED = 2**63 - 1


def new_seed() -> int:
    """A fresh random seed for a new planet or a new run."""
    return secrets.randbelow(MAX_SEED)


def derive_seed(seed: int, *names: str) -> int:
    """A child seed for the stream at path `names` under `seed`. A path is data: the words in it count as they read,
    without the marks of the prose they may come from (marks.py)."""
    h = hashlib.sha256(str(seed).encode())
    for name in names:
        h.update(b"/")
        h.update(marks.plain(name).encode())
    return int.from_bytes(h.digest()[:8], "big") & MAX_SEED


def stream(seed: int, *names: str) -> random.Random:
    """A `random.Random` for the stream at path `names` under `seed`."""
    return random.Random(derive_seed(seed, *names))
