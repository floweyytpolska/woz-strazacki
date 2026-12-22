"""Pomiary ze zdjecia na plaszczyznie (np. bok wozu) przez homografie.

Plik JSON:
  {"odniesienie": [[[u, v], [x_mm, z_mm]], ...],    co najmniej 4 punkty
   "zmierz": {"nazwa": [u, v], ...},
   "odcinki": [["nazwa1", "nazwa2"], ...]}
Punkty musza lezec na jednej plaszczyznie (tej samej co odniesienie), inaczej
wynik jest zafalszowany przez perspektywe. Pure Python, bez numpy.
"""
from __future__ import annotations

import json
import math
from pathlib import Path


def _solve(matrix: list[list[float]], vector: list[float]) -> list[float]:
    n = len(vector)
    rows = [matrix[i] + [vector[i]] for i in range(n)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(rows[r][col]))
        if abs(rows[pivot][col]) < 1e-12:
            raise ValueError("Punkty odniesienia sa wspolliniowe albo powtorzone")
        rows[col], rows[pivot] = rows[pivot], rows[col]
        for r in range(col + 1, n):
            factor = rows[r][col] / rows[col][col]
            rows[r] = [a - factor * b for a, b in zip(rows[r], rows[col])]
    result = [0.0] * n
    for r in range(n - 1, -1, -1):
        rest = sum(rows[r][c] * result[c] for c in range(r + 1, n))
        result[r] = (rows[r][n] - rest) / rows[r][r]
    return result


def _normalise(points):
    cx = sum(p[0] for p in points) / len(points)
    cy = sum(p[1] for p in points) / len(points)
    spread = sum(math.hypot(p[0] - cx, p[1] - cy) for p in points) / len(points) or 1.0
    return cx, cy, math.sqrt(2) / spread


def homography(pixels, plane):
    """Zwraca funkcje piksel -> (x, z) w mm."""
    if len(pixels) < 4:
        raise ValueError("Potrzeba co najmniej 4 punktow odniesienia")
    pcx, pcy, ps = _normalise(pixels)
    mcx, mcy, ms = _normalise(plane)
    rows, values = [], []
    for (u, v), (x, y) in zip(pixels, plane):
        a, b = (u - pcx) * ps, (v - pcy) * ps
        c, d = (x - mcx) * ms, (y - mcy) * ms
        rows.append([a, b, 1, 0, 0, 0, -a * c, -b * c])
        values.append(c)
        rows.append([0, 0, 0, a, b, 1, -a * d, -b * d])
        values.append(d)
    normal = [[sum(r[i] * r[j] for r in rows) for j in range(8)] for i in range(8)]
    right = [sum(r[i] * value for r, value in zip(rows, values)) for i in range(8)]
    h = _solve(normal, right)

    def apply(u: float, v: float) -> tuple[float, float]:
        a, b = (u - pcx) * ps, (v - pcy) * ps
        w = h[6] * a + h[7] * b + 1
        return ((h[0] * a + h[1] * b + h[2]) / w / ms + mcx,
                (h[3] * a + h[4] * b + h[5]) / w / ms + mcy)

    return apply


def measure(spec_file: Path) -> dict:
    spec = json.loads(spec_file.read_text(encoding="utf-8"))
    pixels = [pair[0] for pair in spec["odniesienie"]]
    plane = [pair[1] for pair in spec["odniesienie"]]
    to_plane = homography(pixels, plane)
    errors = [math.dist(to_plane(*p), q) for p, q in zip(pixels, plane)]
    points = {name: to_plane(*uv) for name, uv in spec.get("zmierz", {}).items()}
    segments = {f"{a}-{b}": round(math.dist(points[a], points[b]))
                for a, b in spec.get("odcinki", [])}
    return {
        "blad_odniesienia_mm": round(max(errors), 1),
        "punkty_mm": {n: [round(x), round(y)] for n, (x, y) in points.items()},
        "odcinki_mm": segments,
    }
