"""Operacje na obrazach w numpy (bez zewnetrznych bibliotek)."""
from __future__ import annotations

from pathlib import Path

import bpy
import numpy as np

_FONT = {
    "0": "111101101101111", "1": "010110010010111", "2": "111001111100111",
    "3": "111001111001111", "4": "101101111001001", "5": "111100111001111",
    "6": "111100111101111", "7": "111001001001001", "8": "111101111101111",
    "9": "111101111001111",
}


def load(path: Path) -> np.ndarray:
    """RGBA float (H, W, 4), wiersz 0 = gora, wartosci tak jak w pliku."""
    image = bpy.data.images.load(str(path), check_existing=False)
    image.colorspace_settings.name = "sRGB"
    width, height = image.size
    pixels = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    bpy.data.images.remove(image)
    return pixels.reshape(height, width, 4)[::-1].copy()


def save(array: np.ndarray, path: Path) -> None:
    height, width = array.shape[:2]
    image = bpy.data.images.new("_zapis", width, height, alpha=True)
    image.pixels.foreach_set(np.ascontiguousarray(array[::-1], dtype=np.float32).ravel())
    image.filepath_raw = str(path)
    image.file_format = "PNG"
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save()
    bpy.data.images.remove(image)


def resize(array: np.ndarray, width: int) -> np.ndarray:
    """Zmiana szerokosci z zachowaniem proporcji (interpolacja dwuliniowa)."""
    h, w = array.shape[:2]
    if w == width:
        return array
    height = round(h * width / w)
    ys = np.clip((np.arange(height) + 0.5) * h / height - 0.5, 0, h - 1)
    xs = np.clip((np.arange(width) + 0.5) * w / width - 0.5, 0, w - 1)
    y0, x0 = ys.astype(int), xs.astype(int)
    y1, x1 = np.minimum(y0 + 1, h - 1), np.minimum(x0 + 1, w - 1)
    fy, fx = (ys - y0)[:, None, None], (xs - x0)[None, :, None]
    top = array[y0][:, x0] * (1 - fx) + array[y0][:, x1] * fx
    bottom = array[y1][:, x0] * (1 - fx) + array[y1][:, x1] * fx
    return (top * (1 - fy) + bottom * fy).astype(np.float32)


def fill(array, x0, y0, x1, y1, color, alpha: float = 1.0) -> None:
    h, w = array.shape[:2]
    x0, x1 = max(0, int(x0)), min(w, int(x1))
    y0, y1 = max(0, int(y0)), min(h, int(y1))
    if x1 > x0 and y1 > y0:
        array[y0:y1, x0:x1, :3] = array[y0:y1, x0:x1, :3] * (1 - alpha) + np.array(color) * alpha


def number(array, x: int, y: int, value: int, color=(1, 1, 0), size: int = 3) -> None:
    text = str(value)
    fill(array, x - 1, y - 1, x + len(text) * 4 * size + 1, y + 5 * size + 1, (0, 0, 0), 0.7)
    for index, char in enumerate(text):
        for bit, on in enumerate(_FONT[char]):
            if on == "1":
                cx = x + index * 4 * size + (bit % 3) * size
                cy = y + (bit // 3) * size
                fill(array, cx, cy, cx + size, cy + size, color)


def cross(array, x: float, y: float, color, radius: int = 9, width: int = 2) -> None:
    fill(array, x - radius, y - width / 2, x + radius, y + width / 2 + 1, color)
    fill(array, x - width / 2, y - radius, x + width / 2 + 1, y + radius, color)


def grid(source: Path, target: Path, step: int = 100) -> tuple[int, int]:
    """Siatka z opisami co `step` px, do odczytu wspolrzednych punktow ze zdjec."""
    array = load(source)
    h, w = array.shape[:2]
    size = max(2, round(w / 700))
    for x in range(step, w, step):
        fill(array, x, 0, x + 1, h, (1, 1, 0), 0.55)
    for y in range(step, h, step):
        fill(array, 0, y, w, y + 1, (1, 1, 0), 0.55)
    for x in range(step, w, step):
        number(array, x + 3, 3, x, size=size)
    for y in range(step, h, step):
        number(array, 3, y + 3, y, size=size)
    save(array, target)
    return w, h
