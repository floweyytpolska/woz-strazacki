"""Szczelne bryly i operacje boolowskie. Jednostka sceny: 1 = 1 mm wydruku.

Wszystkie prymitywy sa zamkniete i maja normalne na zewnatrz, dzieki czemu
mozna je laczyc solverem MANIFOLD.
"""
from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Matrix, Vector


def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    units = bpy.context.scene.unit_settings
    units.system = "METRIC"
    units.scale_length = 0.001
    units.length_unit = "MILLIMETERS"


def collection(name: str) -> bpy.types.Collection:
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def new_object(name: str, verts, faces, col: str = "robocze") -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection(col).objects.link(obj)
    return obj


def recalc_normals(obj: bpy.types.Object) -> None:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bm.calc_volume(signed=True) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()


def remove(obj: bpy.types.Object) -> None:
    mesh = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    if mesh and mesh.users == 0:
        bpy.data.meshes.remove(mesh)


# ---------------------------------------------------------------- prymitywy

def box(x0, x1, y0, y1, z0, z1, name="box") -> bpy.types.Object:
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    z0, z1 = sorted((z0, z1))
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
         (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return new_object(name, v, f)


def round_polygon(points, radii, segments: int = 8,
                  bed=None) -> list[tuple[float, float]]:
    """Zaokragla naroza wielokata 2D. radii: liczba albo lista (0 = ostry).

    bed: wersor (w ukladzie profilu) wskazujacy sciane, ktora bedzie lezala na
    stole. Luk przy tej scianie konczy sie wtedy prosta pod 45 st., bo samo
    zaokraglenie zaczynaloby sie od nawisu, ktory drukuje sie brzydko.
    """
    n = len(points)
    if not isinstance(radii, (list, tuple)):
        radii = [radii] * n
    out: list[tuple[float, float]] = []
    for i in range(n):
        p = Vector(points[i]).to_2d()
        a = Vector(points[i - 1]).to_2d() - p
        b = Vector(points[(i + 1) % n]).to_2d() - p
        r = radii[i]
        if r <= 0:
            out.append((p.x, p.y))
            continue
        la, lb = a.length, b.length
        a.normalize()
        b.normalize()
        half = math.acos(max(-1.0, min(1.0, a.dot(b)))) / 2.0
        if half < 1e-3 or half > math.pi / 2 - 1e-3:
            out.append((p.x, p.y))
            continue
        cut = min(r / math.tan(half), la * 0.49, lb * 0.49)
        r = cut * math.tan(half)
        start, end = p + a * cut, p + b * cut
        centre = p + (a + b).normalized() * (r / math.sin(half))
        a0 = math.atan2(start.y - centre.y, start.x - centre.x)
        a1 = math.atan2(end.y - centre.y, end.x - centre.x)
        delta = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        arc = []
        for s in range(segments + 1):
            ang = a0 + delta * s / segments
            arc.append(Vector((centre.x + r * math.cos(ang), centre.y + r * math.sin(ang))))
        if bed is not None:
            arc = _print_friendly(arc, centre, r, Vector(bed).normalized())
        out += [(q.x, q.y) for q in arc]
    return out


def _print_friendly(arc, centre, radius, bed):
    """Zastepuje czesc luku o nachyleniu > 45 st. styczna pod 45 st."""
    limit = math.cos(math.radians(45))
    face_level = max((q - centre).dot(bed) for q in arc)
    if face_level < radius * 0.99:        # ten luk nie dochodzi do sciany stolowej
        return arc
    steep = [(q - centre).normalized().dot(bed) > limit + 1e-6 for q in arc]
    if not any(steep):
        return arc
    normal = (arc[0] if steep[-1] else arc[-1]) - centre      # normalna sciany bocznej
    side = normal - bed * normal.dot(bed)
    if side.length < 1e-6:
        return arc
    side.normalize()
    half = math.sqrt(0.5)
    touch = centre + (bed + side) * (radius * half)           # punkt stycznosci 45 st.
    rise = face_level - (touch - centre).dot(bed)
    corner = touch + (bed - side) * rise                      # prosta 45 st. do sciany
    keep = [q for q, is_steep in zip(arc, steep) if not is_steep]
    if steep[-1]:
        return keep + [touch, corner]
    return [corner, touch] + keep


def prism(profile, lo: float, hi: float, axis: str = "Y", name="prism") -> bpy.types.Object:
    """Wyciaga wielokat 2D wzdluz osi.

    axis="Y": profil (x, z), axis="X": profil (y, z), axis="Z": profil (x, y).
    """
    def to3d(u, v, w):
        return {"Y": (u, w, v), "X": (w, u, v), "Z": (u, v, w)}[axis]

    n = len(profile)
    verts = [to3d(u, v, lo) for u, v in profile] + [to3d(u, v, hi) for u, v in profile]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, i + n, j + n, j))
    obj = new_object(name, verts, faces)
    recalc_normals(obj)
    return obj


def revolve(profile, segments: int = 48, name="revolve") -> bpy.types.Object:
    """Bryla obrotowa wokol osi Z z zamknietego profilu (r, z), r >= 0.

    Punkty o r == 0 staja sie biegunami na osi.
    """
    verts: list[tuple[float, float, float]] = []
    rings: list[list[int]] = []
    for r, z in profile:
        if r <= 1e-9:
            rings.append([len(verts)] * segments)
            verts.append((0.0, 0.0, z))
        else:
            start = len(verts)
            for s in range(segments):
                a = 2 * math.pi * s / segments
                verts.append((r * math.cos(a), r * math.sin(a), z))
            rings.append(list(range(start, start + segments)))
    faces = []
    n = len(rings)
    for i in range(n):
        a, b = rings[i], rings[(i + 1) % n]
        for s in range(segments):
            t = (s + 1) % segments
            quad = [a[s], a[t], b[t], b[s]]
            face = []
            for idx in quad:
                if idx not in face:
                    face.append(idx)
            if len(face) >= 3:
                faces.append(tuple(face))
    obj = new_object(name, verts, faces)
    recalc_normals(obj)
    return obj


def place_along(obj: bpy.types.Object, origin, direction) -> bpy.types.Object:
    """Obraca bryle zbudowana wzdluz +Z na kierunek `direction` i przesuwa."""
    rot = Vector((0, 0, 1)).rotation_difference(Vector(direction).normalized())
    obj.data.transform(Matrix.Translation(Vector(origin)) @ rot.to_matrix().to_4x4())
    obj.data.update()
    return obj


def cylinder(p0, p1, radius: float, segments: int = 24,
             circumscribed: bool = False, name="cyl") -> bpy.types.Object:
    """Walec od p0 do p1. circumscribed=True: srednica miedzy sciankami = 2r."""
    p0, p1 = Vector(p0), Vector(p1)
    if circumscribed:
        radius /= math.cos(math.pi / segments)
    length = (p1 - p0).length
    obj = revolve([(0, 0), (radius, 0), (radius, length), (0, length)], segments, name)
    return place_along(obj, p0, p1 - p0)


def rod(points, diameter: float, segments: int = 8, name="rod") -> bpy.types.Object:
    """Pret po lamanej (porecze, ramiona lusterek). Srednica = wymiar min."""
    pts = [Vector(p) for p in points]
    parts = []
    for a, b in zip(pts, pts[1:]):
        d = (b - a).normalized() * (diameter * 0.35)
        parts.append(cylinder(a - d, b + d, diameter / 2, segments, circumscribed=True))
    return union(parts[0], parts[1:], name=name)


def teardrop(p0, p1, radius: float, up=(0, 0, 1), segments: int = 32,
             name="kropla") -> bpy.types.Object:
    """Otwor lzowy do poziomych gniazd (druk bez podpor); czubek w strone `up`."""
    p0, p1 = Vector(p0), Vector(p1)
    axis = (p1 - p0).normalized()
    up = Vector(up)
    up = (up - axis * up.dot(axis)).normalized()
    side = axis.cross(up)
    ring = []
    for s in range(segments + 1):
        a = math.radians(45) - math.radians(270) * s / segments   # od 45 do -225 st.
        ring.append((radius * math.cos(a), radius * math.sin(a)))
    ring.append((0.0, radius * math.sqrt(2)))
    n = len(ring)
    verts = [p0 + side * u + up * v for u, v in ring] + [p1 + side * u + up * v for u, v in ring]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, i + n, j + n, j))
    obj = new_object(name, verts, faces)
    recalc_normals(obj)
    return obj


# ---------------------------------------------------------------- boole

def _boolean(base: bpy.types.Object, others, operation: str,
             solver: str = "MANIFOLD") -> bpy.types.Object:
    """Stosuje operacje do `base` i usuwa obiekty `others`."""
    others = list(others)
    if not others:
        return base
    temp = bpy.data.collections.new("_bool")
    bpy.context.scene.collection.children.link(temp)
    for other in others:
        temp.objects.link(other)

    def evaluate(chosen: str):
        mod = base.modifiers.new("b", "BOOLEAN")
        mod.operation = operation
        mod.solver = chosen
        mod.operand_type = "COLLECTION"
        mod.collection = temp
        depsgraph = bpy.context.evaluated_depsgraph_get()
        mesh = bpy.data.meshes.new_from_object(base.evaluated_get(depsgraph))
        base.modifiers.remove(mod)
        return mesh

    mesh = evaluate(solver)
    if operation != "INTERSECT" and len(mesh.polygons) == 0:
        bpy.data.meshes.remove(mesh)
        mesh = evaluate("EXACT")
    old = base.data
    base.data = mesh
    if old.users == 0:
        bpy.data.meshes.remove(old)
    for other in others:
        remove(other)
    bpy.data.collections.remove(temp)
    return base


def union(base, others, name: str | None = None) -> bpy.types.Object:
    _boolean(base, others, "UNION")
    if name:
        base.name = base.data.name = name
    return base


def difference(base, cutters) -> bpy.types.Object:
    return _boolean(base, cutters, "DIFFERENCE")


def intersection_volume(a: bpy.types.Object, b: bpy.types.Object) -> float:
    """Objetosc czesci wspolnej dwoch czesci (mm3); obiekty zostaja bez zmian."""
    lo_a, hi_a = bounds(a)
    lo_b, hi_b = bounds(b)
    if any(hi_a[i] <= lo_b[i] or hi_b[i] <= lo_a[i] for i in range(3)):
        return 0.0
    ca, cb = duplicate(a, "_ia"), duplicate(b, "_ib")
    _boolean(ca, [cb], "INTERSECT", solver="EXACT")
    bm = bmesh.new()
    bm.from_mesh(ca.data)
    volume = abs(bm.calc_volume(signed=True)) if bm.faces else 0.0
    bm.free()
    remove(ca)
    return volume


def duplicate(obj, name: str, col: str = "robocze") -> bpy.types.Object:
    copy = bpy.data.objects.new(name, obj.data.copy())
    copy.matrix_world = obj.matrix_world.copy()
    collection(col).objects.link(copy)
    return copy


def bounds(obj) -> tuple[Vector, Vector]:
    pts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    if not pts:
        return Vector((0, 0, 0)), Vector((0, 0, 0))
    lo = Vector(min(p[i] for p in pts) for i in range(3))
    hi = Vector(max(p[i] for p in pts) for i in range(3))
    return lo, hi


def clean(obj: bpy.types.Object, distance: float = 2e-4) -> None:
    """Scala wierzcholki, ktore i tak zlalyby sie w STL (float32).

    Bez "dissolve degenerate": potrafi zostawic otwarta krawedz w siatce,
    ktora po solverze MANIFOLD byla szczelna.
    """
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=distance)
    wires = [e for e in bm.edges if not e.link_faces]
    bmesh.ops.delete(bm, geom=wires, context="EDGES")
    lonely = [v for v in bm.verts if not v.link_edges]
    bmesh.ops.delete(bm, geom=lonely, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


# ---------------------------------------------------------------- detale

def panel_grooves(face_axis: str, face: float, outward: int, u0, u1, z0, z1,
                  width: float = 1.0, depth: float = 0.5) -> list[bpy.types.Object]:
    """Noze rowkow obrysu drzwi/skrytki na plaskiej scianie (profil V).

    face_axis="Y": sciana boczna y=face (u = x); face_axis="X": przod/tyl
    x=face (u = y). outward = +1 lub -1 (kierunek normalnej sciany).
    width to szerokosc rowka na powierzchni; przy width = 2*depth scianki V maja
    45 stopni, wiec rowek nie wymaga podpor w zadnym ulozeniu.
    """
    tip = face - outward * depth
    base = face + outward * 0.3
    half = width / 2 * (depth + 0.3) / depth
    along_u = "X" if face_axis == "Y" else "Y"
    out = []
    for z in (z0, z1):                       # linie poziome
        profile = [(tip, z), (base, z - half), (base, z + half)]
        out.append(prism(profile, u0 - width / 4, u1 + width / 4, axis=along_u))
    for u in (u0, u1):                       # linie pionowe
        if face_axis == "Y":
            profile = [(u, tip), (u - half, base), (u + half, base)]
        else:
            profile = [(tip, u), (base, u - half), (base, u + half)]
        out.append(prism(profile, z0, z1, axis="Z"))
    return out


def recess(face_axis: str, face: float, outward: int, u0, u1, z0, z1,
           depth: float = 0.5, name="wneka") -> bpy.types.Object:
    """Noz plytkiej wneki (szyba) ze skosami 45 st. dookola - bez podpor."""
    inner, outer = face - outward * depth, face + outward * 0.3
    grow = depth + 0.3
    rings = [(inner, u0, u1, z0, z1), (outer, u0 - grow, u1 + grow, z0 - grow, z1 + grow)]
    verts = []
    for d, a, b, c, e in rings:
        for u, z in ((a, c), (b, c), (b, e), (a, e)):
            verts.append((u, d, z) if face_axis == "Y" else (d, u, z))
    faces = [(0, 1, 2, 3), (7, 6, 5, 4)]
    faces += [(i, i + 4, (i + 1) % 4 + 4, (i + 1) % 4) for i in range(4)]
    obj = new_object(name, verts, faces)
    recalc_normals(obj)
    return obj


def compartment(face_axis: str, face: float, outward: int, u0, u1, z0, z1,
                width: float = 1.0, depth: float = 0.5,
                inset: float = 1.8) -> list[bpy.types.Object]:
    """Skrytka z zaluzja: obrys + poziome listwy.

    Listwy koncza sie `inset` od osi obrysu, zeby zeberko miedzy nimi a rowkiem
    obrysu mialo co najmniej 1,2 mm.
    """
    return (panel_grooves(face_axis, face, outward, u0, u1, z0, z1, width, depth)
            + shutter_grooves(face_axis, face, outward, u0 + inset, u1 - inset, z0, z1))


def shutter_grooves(face_axis: str, face: float, outward: int, u0, u1, z0, z1,
                    pitch: float = 1.6, depth: float = 0.45,
                    mouth: float = 0.9) -> list[bpy.types.Object]:
    """Noze poziomych rowkow zaluzji (profil V, drukuje sie bez podpor)."""
    count = max(1, int((z1 - z0) / pitch) - 1)
    step = (z1 - z0) / (count + 1)
    out = []
    for i in range(1, count + 1):
        z = z0 + step * i
        tip = face - outward * depth
        base = face + outward * 0.3
        half = mouth / 2 * (depth + 0.3) / depth
        profile = [(tip, z), (base, z - half), (base, z + half)]
        if face_axis == "Y":
            # profil (y, z) wyciagany wzdluz X
            out.append(prism(profile, u0, u1, axis="X"))
        else:
            out.append(prism(profile, u0, u1, axis="Y"))
    return out
