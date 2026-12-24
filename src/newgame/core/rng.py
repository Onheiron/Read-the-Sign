"""Named random streams.

Every random choice in the game draws from a stream named after what it is for
(``stream(seed, "terrain", "height")``). A stream depends only on its name, so adding a
draw to one part of the game never changes what another part rolls.
"""

from __future__ import annotations

import hashlib
import random

import numpy as np


def seed_of(*parts: object) -> int:
    """A 64-bit seed from any parts, the same on every machine and run."""
    text = "\x1f".join(str(p) for p in parts)
    return int.from_bytes(hashlib.sha256(text.encode()).digest()[:8], "big")


def stream(*parts: object) -> random.Random:
    return random.Random(seed_of(*parts))


def array_stream(*parts: object) -> np.random.Generator:
    return np.random.default_rng(seed_of(*parts))
