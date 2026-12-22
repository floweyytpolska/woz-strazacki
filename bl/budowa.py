"""Budowa modelu z pliku konfiguracji, kontrola i eksport czesci."""
from __future__ import annotations

import importlib
import json
import math
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import bpy
from mathutils import Matrix

from woz import siatki
from . import geom, kontrola, orientacja

ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Part:
    name: str
    obj: bpy.types.Object
    color: str = "#B0B0B0"
    down: str | None = None      # wymuszone ulozenie, np. "-Z"
    loose: bool = False          # kilka osobnych bryl (drobiazgi) jest dozwolone
    note: str = ""


@dataclass
class Context:
    params: dict
    printer: dict
    points: dict = field(default_factory=dict)   # nazwane punkty do dopasowania zdjec

    @property
    def scale(self) -> float:
        return float(self.printer["skala"])

    def mm(self, real_mm: float) -> float:
        """Wymiar rzeczywisty (mm) na wymiar wydruku (mm)."""
        return real_mm / self.scale

    def thick(self, real_mm: float) -> float:
        """Jak mm(), ale nie cieniej niz minimalna scianka."""
        return max(self.mm(real_mm), float(self.printer["min_scianka"]))


def load_config(vehicle_file: Path) -> tuple[dict, dict]:
    params = tomllib.loads(vehicle_file.read_text(encoding="utf-8"))
    printer = tomllib.loads((ROOT / "config" / "druk.toml").read_text(encoding="utf-8"))["druk"]
    return params, printer


def build(vehicle_file: Path) -> tuple[list[Part], Context]:
    params, printer = load_config(vehicle_file)
    geom.reset_scene()
    ctx = Context(params, printer)
    module = importlib.import_module(f"modele.{params['model']}")
    parts = module.build(ctx)
    for part in parts:
        geom.clean(part.obj)
        part.obj.name = part.obj.data.name = part.name
        col = geom.collection("czesci")
        for old in list(part.obj.users_collection):
            old.objects.unlink(part.obj)
        col.objects.link(part.obj)
        _paint(part)
    return parts, ctx


def _paint(part: Part) -> None:
    mat = bpy.data.materials.get(part.color)
    if mat is None:
        mat = bpy.data.materials.new(part.color)
        rgb = [(int(part.color[i:i + 2], 16) / 255) ** 2.2 for i in (1, 3, 5)]
        mat.diffuse_color = (*rgb, 1)
        mat.use_nodes = True
        shader = mat.node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = (*rgb, 1)
        shader.inputs["Roughness"].default_value = 0.55
    part.obj.data.materials.clear()
    part.obj.data.materials.append(mat)


def triangles(obj, matrix: Matrix):
    mesh = obj.data
    mesh.calc_loop_triangles()
    verts = [tuple(matrix @ v.co) for v in mesh.vertices]
    tris = [tuple(t.vertices) for t in mesh.loop_triangles]
    return verts, tris


def check(parts: list[Part], ctx: Context) -> dict:
    min_wall = float(ctx.printer["min_scianka"])
    report: dict = {"czesci": {}, "przenikanie": []}
    for part in parts:
        mesh = kontrola.mesh_report(part.obj)
        walls = kontrola.thickness_report(part.obj, min_wall)
        ok = mesh["ok"] and walls["ok"] and (part.loose or mesh["skorupy"] == 1)
        report["czesci"][part.name] = {"ok": ok, "siatka": mesh, "scianki": walls}
    for i, first in enumerate(parts):
        for second in parts[i + 1:]:
            volume = geom.intersection_volume(first.obj, second.obj)
            if volume > 0.5:
                report["przenikanie"].append([first.name, second.name, round(volume, 2)])
    report["ok"] = (all(c["ok"] for c in report["czesci"].values())
                    and not report["przenikanie"])
    return report


def export(parts: list[Part], ctx: Context, out: Path) -> dict:
    """STL kazdej czesci w ulozeniu do druku, 3MF calosci i 3MF plyt."""
    limits = {"short_overhang": float(ctx.printer["nawis_max"]),
              "bridge_max": float(ctx.printer["most_max"])}
    stl_dir = out / "stl"
    stl_dir.mkdir(parents=True, exist_ok=True)
    for old in list(stl_dir.glob("*.stl")) + list(out.glob("plyta_*.3mf")):
        old.unlink()
    assembled, printable, sizes, layout = [], {}, {}, {}
    for part in parts:
        verts, tris = triangles(part.obj, part.obj.matrix_world)
        assembled.append({"name": part.name, "verts": verts, "tris": tris, "color": part.color})
        chosen, options = orientacja.best(part.obj, part.down, **limits)
        matrix = orientacja.rotation_for(chosen["dol"]) @ part.obj.matrix_world
        verts, tris = triangles(part.obj, matrix)
        lo = [min(v[i] for v in verts) for i in range(3)]
        hi = [max(v[i] for v in verts) for i in range(3)]
        shift = (-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])
        verts = [tuple(v[i] + shift[i] for i in range(3)) for v in verts]
        siatki.write_stl(stl_dir / f"{part.name}.stl", verts, tris)
        printable[part.name] = {"name": part.name, "verts": verts, "tris": tris,
                                "color": part.color}
        sizes[part.name] = (hi[0] - lo[0], hi[1] - lo[1])
        layout[part.name] = {"wybrane": chosen, "warianty": options,
                             "rozmiar_mm": [round(hi[i] - lo[i], 1) for i in range(3)]}
    siatki.write_3mf(out / "calosc_zlozona.3mf", assembled)
    plates = siatki.pack(sizes, float(ctx.printer["stol_x"]), float(ctx.printer["stol_y"]))
    for number, plate in enumerate(plates, start=1):
        content = []
        for name, (x, y, rotated) in plate.items():
            item = dict(printable[name])
            if rotated:
                item["verts"] = [(-vy, vx, vz) for vx, vy, vz in item["verts"]]
            item["offset"] = (x, y, 0)
            content.append(item)
        siatki.write_3mf(out / f"plyta_{number}.3mf", content)
    return {"ulozenie": layout, "plyty": [sorted(p) for p in plates]}


def model_bounds(parts: list[Part]):
    lows, highs = zip(*(geom.bounds(p.obj) for p in parts))
    return ([min(v[i] for v in lows) for i in range(3)],
            [max(v[i] for v in highs) for i in range(3)])


def run(vehicle_file: Path, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    parts, ctx = build(vehicle_file)
    report = check(parts, ctx)
    report.update(export(parts, ctx, out))
    lo, hi = model_bounds(parts)
    report["wymiary_modelu_mm"] = [round(hi[i] - lo[i], 2) for i in range(3)]
    report["wymiary_rzeczywiste_mm"] = [round((hi[i] - lo[i]) * ctx.scale) for i in range(3)]
    (out / "punkty.json").write_text(json.dumps(ctx.points, indent=1), encoding="utf-8")
    (out / "kontrola.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "model.blend"), compress=True)
    return report
