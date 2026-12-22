"""Dopasowanie kamery do zdjecia z par punktow (piksel <-> punkt modelu).

Niewiadome: obrot, polozenie, ogniskowa w pikselach i opcjonalnie przesuniecie
punktu glownego (zdjecia kadrowane). Levenberg-Marquardt z wieloma startami.
Uklad kamery jak w Blenderze: patrzy wzdluz -Z, Y w gore.
"""
from __future__ import annotations

import math

import numpy as np


def rodrigues(vector) -> np.ndarray:
    theta = float(np.linalg.norm(vector))
    if theta < 1e-12:
        return np.eye(3)
    k = np.asarray(vector) / theta
    skew = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(theta) * skew + (1 - math.cos(theta)) * skew @ skew


def project(points, rotation, position, focal, width, height, shift=(0.0, 0.0)):
    """Zwraca (piksele Nx2, glebokosc N). Glebokosc > 0 przed kamera."""
    local = (points - position) @ rotation
    depth = -local[:, 2]
    safe = np.where(depth > 1e-6, depth, 1e-6)
    u = width / 2 + shift[0] + focal * local[:, 0] / safe
    v = height / 2 + shift[1] - focal * local[:, 1] / safe
    return np.stack([u, v], axis=1), depth


def _look(position, target) -> np.ndarray:
    back = position - target
    back /= np.linalg.norm(back)
    right = np.cross([0.0, 0.0, 1.0], back)
    if np.linalg.norm(right) < 1e-6:
        right = np.array([1.0, 0.0, 0.0])
    right /= np.linalg.norm(right)
    return np.column_stack([right, np.cross(back, right), back])


def _refine(points, pixels, width, height, start, free_shift, iterations=120):
    rotation, position, focal = start
    shift = np.zeros(2)
    size = float(np.ptp(points, axis=0).max()) or 1.0
    count = 9 if free_shift else 7
    steps = np.array([1e-6] * 3 + [size * 1e-6] * 3 + [1e-6] + [1e-3] * 2)

    def residual(delta):
        rot = rotation @ rodrigues(delta[:3])
        foc = focal * math.exp(float(np.clip(delta[6], -1, 1)))
        sh = shift + delta[7:9] if free_shift else shift
        uv, depth = project(points, rot, position + delta[3:6], foc, width, height, sh)
        behind = np.where(depth <= size * 0.05, (size * 0.05 - depth) * 1000, 0.0)
        parts = [(uv - pixels).ravel(), behind]
        if free_shift:      # slaby priorytet: punkt glowny blisko srodka
            parts.append(sh * 0.02)
        return np.concatenate(parts)

    damping = 1e-3
    zero = np.zeros(9)
    current = residual(zero)
    for _ in range(iterations):
        jacobian = np.zeros((len(current), count))
        for k in range(count):
            delta = zero.copy()
            delta[k] = steps[k]
            jacobian[:, k] = (residual(delta) - current) / steps[k]
        normal = jacobian.T @ jacobian
        gradient = jacobian.T @ current
        improved = False
        for _attempt in range(8):
            matrix = normal + damping * np.diag(np.diag(normal) + 1e-9)
            try:
                move = np.linalg.solve(matrix, -gradient)
            except np.linalg.LinAlgError:
                damping *= 10
                continue
            delta = zero.copy()
            delta[:count] = move
            trial = residual(delta)
            if trial @ trial < current @ current:
                rotation = rotation @ rodrigues(delta[:3])
                position = position + delta[3:6]
                focal *= math.exp(float(np.clip(delta[6], -1, 1)))
                if free_shift:
                    shift = shift + delta[7:9]
                gain = 1 - (trial @ trial) / (current @ current)
                current = trial
                damping = max(damping / 10, 1e-7)
                improved = gain > 1e-9
                break
            damping *= 10
        if not improved:
            break
    uv, depth = project(points, rotation, position, focal, width, height, shift)
    error = float(np.sqrt(np.mean(np.sum((uv - pixels) ** 2, axis=1))))
    if np.any(depth <= 0) or not 0.3 * width < focal < 30 * width:
        error += 1e6
    return error, rotation, position, focal, shift


def fit(points, pixels, width: int, height: int, free_shift: bool | None = None) -> dict:
    """Szuka kamery o najmniejszym bledzie rzutowania (RMS w pikselach)."""
    points = np.asarray(points, float)
    pixels = np.asarray(pixels, float)
    if len(points) < 4:
        raise ValueError("Potrzeba co najmniej 4 par punktow (lepiej 6 i wiecej)")
    if free_shift is None:
        free_shift = len(points) >= 8
    centre = points.mean(axis=0)
    size = float(np.ptp(points, axis=0).max())
    starts = []
    for azimuth in range(0, 360, 30):
        for elevation in (-5, 10, 35, 75):
            for focal_factor in (0.9, 1.6, 3.5):
                az, el = math.radians(azimuth), math.radians(elevation)
                direction = np.array([math.cos(el) * math.cos(az),
                                      math.cos(el) * math.sin(az), math.sin(el)])
                focal = focal_factor * width
                position = centre + direction * size * focal_factor * 1.4
                starts.append((_look(position, centre), position, focal))
    rough = sorted((_refine(points, pixels, width, height, s, False, iterations=15)
                    for s in starts), key=lambda r: r[0])[:12]
    best = min((_refine(points, pixels, width, height, (r[1], r[2], r[3]), free_shift)
                for r in rough), key=lambda r: r[0])
    error, rotation, position, focal, shift = best
    return {
        "blad_px": round(error, 2), "rotation": rotation.tolist(),
        "position": position.tolist(), "focal_px": float(focal),
        "shift": shift.tolist(), "width": width, "height": height,
    }
