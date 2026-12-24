"""Smooth noise on a grid, with numpy: octaves of interpolated random lattices."""

from __future__ import annotations

import numpy as np

from ..core.rng import array_stream


def _lattice(rng: np.random.Generator, w: int, h: int, cell: float) -> np.ndarray:
    gw, gh = int(np.ceil(w / cell)) + 2, int(np.ceil(h / cell)) + 2
    grid = rng.random((gh, gw))
    xs = np.arange(w) / cell
    ys = np.arange(h) / cell
    x0, y0 = xs.astype(int), ys.astype(int)
    fx, fy = xs - x0, ys - y0
    sx = fx * fx * (3 - 2 * fx)
    sy = fy * fy * (3 - 2 * fy)
    a = grid[np.ix_(y0, x0)]
    b = grid[np.ix_(y0, x0 + 1)]
    c = grid[np.ix_(y0 + 1, x0)]
    d = grid[np.ix_(y0 + 1, x0 + 1)]
    top = a + (b - a) * sx[None, :]
    bottom = c + (d - c) * sx[None, :]
    return top + (bottom - top) * sy[:, None]


def fbm(w: int, h: int, *name: object, scale: float = 32.0, octaves: int = 5, gain: float = 0.5) -> np.ndarray:
    """Fractal noise in [0, 1]: big shapes from ``scale`` tiles down to small detail."""
    rng = array_stream(*name)
    total = np.zeros((h, w))
    amp, norm, cell = 1.0, 0.0, scale
    for _ in range(octaves):
        total += amp * _lattice(rng, w, h, max(cell, 1.0))
        norm += amp
        amp *= gain
        cell /= 2
    out = total / norm
    lo, hi = out.min(), out.max()
    return (out - lo) / (hi - lo + 1e-12)


def ridged(w: int, h: int, *name: object, scale: float = 24.0, octaves: int = 4) -> np.ndarray:
    """Ridges in [0, 1]: sharp crests where the noise crosses its middle."""
    n = fbm(w, h, *name, scale=scale, octaves=octaves)
    r = 1.0 - np.abs(n * 2 - 1)
    return r ** 2
