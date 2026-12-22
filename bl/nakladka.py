"""Nakladanie renderu modelu na zdjecie z dopasowanej kamery.

Plik dopasowania (JSON):
  {"zdjecie": "referencje/foto/x.jpg",
   "punkty": {"nazwa_punktu_z_punkty.json": [u, v], ...},
   "dodatkowe": [[[x, y, z], [u, v]], ...],
   "wolne_przesuniecie": null}
Punkty modelu sa w mm wydruku, piksele od lewego gornego rogu zdjecia.
"""
from __future__ import annotations

import json
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

from . import kamera, obraz, render


def _edge_material() -> bpy.types.Material:
    """Emisja w kolorze normalnej: bez swiatla i szumu, dobre do wykrywania krawedzi."""
    mat = bpy.data.materials.new("_normalne")
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    geometry = tree.nodes.new("ShaderNodeNewGeometry")
    scale = tree.nodes.new("ShaderNodeVectorMath")
    scale.operation = "MULTIPLY_ADD"
    scale.inputs[1].default_value = (0.4, 0.4, 0.4)
    scale.inputs[2].default_value = (0.5, 0.5, 0.5)
    emission = tree.nodes.new("ShaderNodeEmission")
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(geometry.outputs["True Normal"], scale.inputs[0])
    tree.links.new(scale.outputs[0], emission.inputs["Color"])
    tree.links.new(emission.outputs[0], output.inputs["Surface"])
    return mat


def apply_camera(solution: dict) -> None:
    scene = bpy.context.scene
    cam = render.camera()
    rotation = solution["rotation"]
    position = solution["position"]
    cam.rotation_mode = "XYZ"
    cam.matrix_world = Matrix([[*rotation[0], position[0]], [*rotation[1], position[1]],
                               [*rotation[2], position[2]], [0, 0, 0, 1]])
    width, height = solution["width"], solution["height"]
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.resolution_percentage = 100
    base = max(width, height)
    cam.data.sensor_fit = "HORIZONTAL" if width >= height else "VERTICAL"
    cam.data.sensor_width = cam.data.sensor_height = 36.0
    cam.data.lens = solution["focal_px"] * 36.0 / base
    cam.data.shift_x = -solution["shift"][0] / base
    cam.data.shift_y = solution["shift"][1] / base
    cam.data.clip_start = 1.0
    cam.data.clip_end = 1e6


def overlay(fit_file: Path, points_file: Path, out_dir: Path, root: Path,
            max_width: int = 1600) -> dict:
    spec = json.loads(fit_file.read_text(encoding="utf-8"))
    named = json.loads(points_file.read_text(encoding="utf-8"))
    photo = obraz.load(root / spec["zdjecie"])
    full_height, full_width = photo.shape[:2]
    photo = obraz.resize(photo, min(max_width, full_width))
    height, width = photo.shape[:2]
    factor = width / full_width

    pairs = [(named[name], pixel) for name, pixel in spec.get("punkty", {}).items()]
    pairs += [(p, q) for p, q in spec.get("dodatkowe", [])]
    points = np.array([p for p, _ in pairs], float)
    pixels = np.array([q for _, q in pairs], float) * factor
    solution = kamera.fit(points, pixels, width, height, spec.get("wolne_przesuniecie"))

    apply_camera(solution)
    render.setup(samples=8, transparent=True)
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    mat = _edge_material()
    saved = {}
    for obj in scene.objects:
        if obj.type == "MESH":
            saved[obj.name] = list(obj.data.materials)
            obj.data.materials.clear()
            obj.data.materials.append(mat)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = fit_file.stem
    scene.render.filepath = str(out_dir / f"{stem}_render.png")
    bpy.ops.render.render(write_still=True)
    for name, materials in saved.items():
        data = bpy.data.objects[name].data
        data.materials.clear()
        for material in materials:
            data.materials.append(material)

    rendered = obraz.load(out_dir / f"{stem}_render.png")
    signal = rendered.copy()
    signal[..., :3] *= signal[..., 3:4]
    dx = np.abs(np.diff(signal, axis=1, prepend=signal[:, :1])).max(axis=2)
    dy = np.abs(np.diff(signal, axis=0, prepend=signal[:1])).max(axis=2)
    edges = np.maximum(dx, dy) > 0.06

    lines = photo.copy()
    lines[..., :3] *= 0.85
    lines[edges, :3] = (0.1, 1.0, 0.2)
    blend = photo.copy()
    alpha = rendered[..., 3:4] * 0.5
    blend[..., :3] = photo[..., :3] * (1 - alpha) + rendered[..., :3] * alpha
    projected, _ = kamera.project(points, np.array(solution["rotation"]),
                                  np.array(solution["position"]), solution["focal_px"],
                                  width, height, solution["shift"])
    for canvas in (lines, blend):
        for (pu, pv), (mu, mv) in zip(pixels, projected):
            obraz.cross(canvas, pu, pv, (1, 0.1, 0.1))
            obraz.cross(canvas, mu, mv, (0.1, 0.4, 1))
    obraz.save(lines, out_dir / f"{stem}_linie.png")
    obraz.save(blend, out_dir / f"{stem}_mieszanka.png")

    errors = np.linalg.norm(projected - pixels, axis=1) / factor
    names = list(spec.get("punkty", {})) + [f"dodatkowe[{i}]" for i in range(len(spec.get("dodatkowe", [])))]
    solution["bledy_punktow_px"] = {n: round(float(e), 1) for n, e in zip(names, errors)}
    (out_dir / f"{stem}_kamera.json").write_text(json.dumps(solution, indent=1), encoding="utf-8")
    return solution
