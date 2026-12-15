"""Seeded fractal value noise on a small grid, in pure Python."""

from __future__ import annotations

from . import rng


def _smooth(t: float) -> float:
    return t * t * (3 - 2 * t)


def value_noise(seed: int, name: str, width: int, height: int, cell: float) -> list[list[float]]:
    """Noise in [0, 1]: random values on a lattice of `cell` tiles, smoothly interpolated."""
    r = rng.stream(seed, "noise", name, str(cell))
    gw = int(width / cell) + 2
    gh = int(height / cell) + 2
    lattice = [[r.random() for _ in range(gw)] for _ in range(gh)]
    out = []
    for y in range(height):
        gy, fy = divmod(y / cell, 1)
        gy = int(gy)
        sy = _smooth(fy)
        row = []
        for x in range(width):
            gx, fx = divmod(x / cell, 1)
            gx = int(gx)
            sx = _smooth(fx)
            a = lattice[gy][gx] + (lattice[gy][gx + 1] - lattice[gy][gx]) * sx
            b = lattice[gy + 1][gx] + (lattice[gy + 1][gx + 1] - lattice[gy + 1][gx]) * sx
            row.append(a + (b - a) * sy)
        out.append(row)
    return out


def fractal(seed: int, name: str, width: int, height: int, cell: float = 16, octaves: int = 4) -> list[list[float]]:
    """Several octaves of value noise, normalised to [0, 1]."""
    total = [[0.0] * width for _ in range(height)]
    amp, norm = 1.0, 0.0
    for o in range(octaves):
        layer = value_noise(seed, f"{name}/{o}", width, height, max(cell / 2**o, 1.0))
        for y in range(height):
            for x in range(width):
                total[y][x] += layer[y][x] * amp
        norm += amp
        amp *= 0.5
    lo = min(min(r) for r in total)
    hi = max(max(r) for r in total)
    span = (hi - lo) or 1.0
    return [[(v - lo) / span for v in r] for r in total]
