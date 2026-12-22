"""Wybor ulozenia czesci na stole, tak aby bylo jak najmniej podpor."""
from __future__ import annotations

import math

import bmesh
from mathutils import Matrix, Vector

DOWN = {"-Z": (0, 0, -1), "+Z": (0, 0, 1), "-Y": (0, -1, 0),
        "+Y": (0, 1, 0), "-X": (-1, 0, 0), "+X": (1, 0, 0)}
LIMIT = -math.cos(math.radians(44))   # skosy 45 st. drukuja sie jeszcze bez podpor


def rotation_for(down: str) -> Matrix:
    """Macierz obracajaca kierunek `down` modelu na dol stolu."""
    if down == "+Z":
        return Matrix.Rotation(math.pi, 4, "X")
    return Vector(DOWN[down]).rotation_difference(Vector((0, 0, -1))).to_matrix().to_4x4()


def analyse(obj, down: str, short_overhang: float = 2.0, bridge_max: float = 8.0) -> dict:
    """Pole wymagajace podpor, pole styku ze stolem i wysokosc dla ulozenia."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(rotation_for(down) @ obj.matrix_world)
    bm.normal_update()
    z_low = min(v.co.z for v in bm.verts)
    z_high = max(v.co.z for v in bm.verts)
    contact, hanging = 0.0, set()
    for face in bm.faces:
        if face.normal.z >= LIMIT:
            continue
        if all(v.co.z < z_low + 0.05 for v in face.verts):
            contact += face.calc_area()
        else:
            hanging.add(face)
    support = 0.0
    while hanging:
        seed = hanging.pop()
        stack, cluster = [seed], [seed]
        while stack:
            for edge in stack.pop().edges:
                for other in edge.link_faces:
                    if other in hanging:
                        hanging.remove(other)
                        stack.append(other)
                        cluster.append(other)
        support += _support_area(cluster, short_overhang, bridge_max)
    bm.free()
    return {"dol": down, "podpory_mm2": round(support, 1), "styk_mm2": round(contact, 1),
            "wysokosc_mm": round(z_high - z_low, 1)}


def _support_area(cluster, short_overhang: float, bridge_max: float) -> float:
    xs = [v.co.x for f in cluster for v in f.verts]
    ys = [v.co.y for f in cluster for v in f.verts]
    narrow = min(max(xs) - min(xs), max(ys) - min(ys))
    area = sum(f.calc_area() for f in cluster)
    if narrow <= short_overhang:
        return 0.0
    if narrow <= bridge_max and _is_bridge(cluster):
        return 0.0
    return area


def _is_bridge(cluster) -> bool:
    """Czy nawis ma sciany pod soba z dwoch przeciwnych stron (most)."""
    members = set(cluster)
    directions = []
    for face in cluster:
        for edge in face.edges:
            outside = [f for f in edge.link_faces if f not in members]
            if not outside:
                continue
            middle = (edge.verts[0].co + edge.verts[1].co) / 2
            if outside[0].calc_center_median().z >= middle.z - 1e-3:
                continue
            along = (edge.verts[1].co - edge.verts[0].co).xy
            if along.length < 1e-6:
                continue
            outward = along.orthogonal().normalized()
            if outward.dot((middle - face.calc_center_median()).xy) < 0:
                outward = -outward
            directions.append(outward)
    return any(a.dot(b) < -0.9 for a in directions for b in directions)


def best(obj, forced: str | None = None, **limits) -> tuple[dict, list[dict]]:
    results = [analyse(obj, down, **limits) for down in DOWN]
    if forced:
        chosen = next(r for r in results if r["dol"] == forced)
    else:
        chosen = min(results, key=lambda r: (round(r["podpory_mm2"] / 20), -r["styk_mm2"],
                                             r["wysokosc_mm"]))
    return chosen, results
