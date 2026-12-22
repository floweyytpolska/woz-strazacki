"""Kontrola siatki przed drukiem: szczelnosc, przeciecia, grubosci scianek."""
from __future__ import annotations

import random

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def _shells(bm) -> list[list]:
    seen: set[int] = set()
    shells = []
    bm.faces.ensure_lookup_table()
    for face in bm.faces:
        if face.index in seen:
            continue
        stack, shell = [face], []
        seen.add(face.index)
        while stack:
            current = stack.pop()
            shell.append(current)
            for edge in current.edges:
                for other in edge.link_faces:
                    if other.index not in seen:
                        seen.add(other.index)
                        stack.append(other)
        shells.append(shell)
    return shells


def mesh_report(obj: bpy.types.Object) -> dict:
    """Szczelnosc (manifold), orientacja normalnych, przeciecia, skorupy."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.index_update()
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    bad_verts = sum(1 for v in bm.verts if not v.is_manifold)
    flipped = sum(1 for e in bm.edges if len(e.link_faces) == 2 and not e.is_contiguous)
    loose = sum(1 for v in bm.verts if not v.link_faces)
    volume = bm.calc_volume(signed=True) if bm.faces else 0.0
    shells = len(_shells(bm))

    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.verts.index_update()
    bm.faces.index_update()
    bm.faces.ensure_lookup_table()
    tris = [{v.index for v in f.verts} for f in bm.faces]
    areas = [f.calc_area() for f in bm.faces]
    tree = BVHTree.FromBMesh(bm)
    crossing = 0
    for i, j in tree.overlap(tree):
        if i < j and not (tris[i] & tris[j]) and areas[i] > 1e-6 and areas[j] > 1e-6:
            if _really_crosses(bm.faces[i], bm.faces[j]):
                crossing += 1
    bm.free()
    ok = not (open_edges or bad_verts or flipped or loose or crossing) and volume > 0
    return {
        "ok": ok, "krawedzie_otwarte": open_edges, "wierzcholki_niemanifold": bad_verts,
        "niespojne_normalne": flipped, "luzne_wierzcholki": loose,
        "przeciecia_scian": crossing, "skorupy": shells, "objetosc_mm3": round(volume, 1),
    }


def _really_crosses(f1, f2, eps: float = 1e-4) -> bool:
    """Odrzuca pary tylko stykajace sie (BVH zglasza tez styk bez przeciecia)."""
    for a, b in ((f1, f2), (f2, f1)):
        normal = a.normal
        origin = a.verts[0].co
        side = [(v.co - origin).dot(normal) for v in b.verts]
        if not (max(side) > eps and min(side) < -eps):
            return False
    return True


def thickness_report(obj: bpy.types.Object, min_wall: float, samples: int = 30000,
                     tolerance: float = 0.06, seed: int = 1) -> dict:
    """Probkuje powierzchnie i mierzy odleglosc do przeciwleglej, rownoleglej sciany.

    Liczone sa tylko trafienia w sciany zwrocone przeciwnie (cos < -0.8), wiec
    skosy i naroza nie daja falszywych alarmow.
    """
    mesh = obj.data
    mesh.calc_loop_triangles()
    verts = [obj.matrix_world @ v.co for v in mesh.vertices]
    tris = [tuple(t.vertices) for t in mesh.loop_triangles]
    if not tris:
        return {"ok": False, "min_mm": 0.0, "cienkie_procent": 100.0, "miejsca": []}
    tree = BVHTree.FromPolygons(verts, tris)
    normals, areas = [], []
    for a, b, c in tris:
        cross = (verts[b] - verts[a]).cross(verts[c] - verts[a])
        areas.append(cross.length / 2)
        normals.append(cross.normalized())
    rng = random.Random(seed)
    picks = rng.choices(range(len(tris)), weights=areas, k=samples)
    thin, lowest = [], float("inf")
    for index in picks:
        a, b, c = (verts[i] for i in tris[index])
        r1, r2 = rng.random() ** 0.5, rng.random()
        point = a * (1 - r1) + b * (r1 * (1 - r2)) + c * (r1 * r2)
        normal = normals[index]
        hit, hit_normal, hit_index, dist = tree.ray_cast(point - normal * 1e-4, -normal, 50.0)
        if hit is None or normals[hit_index].dot(normal) > -0.8:
            continue
        dist += 1e-4
        lowest = min(lowest, dist)
        if dist < min_wall - tolerance:
            thin.append((dist, point))
    thin.sort(key=lambda item: item[0])
    places: list[tuple[float, Vector]] = []
    for dist, point in thin:
        if all((point - p).length > 3.0 for _, p in places):
            places.append((dist, point))
        if len(places) >= 8:
            break
    share = 100.0 * len(thin) / samples
    return {
        "ok": share < 0.05,
        "min_mm": None if lowest == float("inf") else round(lowest, 2),
        "cienkie_procent": round(share, 3),
        "miejsca": [[round(d, 2), [round(c, 1) for c in p]] for d, p in places],
    }
