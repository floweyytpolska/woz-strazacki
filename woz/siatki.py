"""Zapis STL i 3MF oraz rozkladanie czesci na plytach stolu (czysty Python)."""
from __future__ import annotations

import struct
import zipfile
from pathlib import Path
from xml.sax.saxutils import quoteattr


def write_stl(path: Path, verts, tris) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as out:
        out.write(b"binary stl".ljust(80, b" "))
        out.write(struct.pack("<I", len(tris)))
        for i, j, k in tris:
            a, b, c = verts[i], verts[j], verts[k]
            u = [b[n] - a[n] for n in range(3)]
            v = [c[n] - a[n] for n in range(3)]
            normal = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2],
                      u[0] * v[1] - u[1] * v[0]]
            length = sum(x * x for x in normal) ** 0.5 or 1.0
            out.write(struct.pack("<12fH", *[x / length for x in normal], *a, *b, *c, 0))


def write_3mf(path: Path, parts: list[dict]) -> None:
    """parts: {name, verts, tris, color "#RRGGBB", offset (x,y,z)}."""
    colors = sorted({p.get("color", "#B0B0B0") for p in parts})
    resources = ['<basematerials id="1">']
    resources += [f'<base name="k{i}" displaycolor="{c}"/>' for i, c in enumerate(colors)]
    resources.append("</basematerials>")
    items = []
    for number, part in enumerate(parts, start=2):
        pindex = colors.index(part.get("color", "#B0B0B0"))
        resources.append(f'<object id="{number}" type="model" pid="1" pindex="{pindex}" '
                         f'name={quoteattr(part["name"])}><mesh><vertices>')
        resources += [f'<vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>' for x, y, z in part["verts"]]
        resources.append("</vertices><triangles>")
        resources += [f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in part["tris"]]
        resources.append("</triangles></mesh></object>")
        ox, oy, oz = part.get("offset", (0, 0, 0))
        items.append(f'<item objectid="{number}" transform="1 0 0 0 1 0 0 0 1 '
                     f'{ox:.4f} {oy:.4f} {oz:.4f}"/>')
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n'
             '<model unit="millimeter" xml:lang="pl-PL" '
             'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
             f'<resources>{"".join(resources)}</resources>'
             f'<build>{"".join(items)}</build></model>')
    types = ('<?xml version="1.0" encoding="UTF-8"?>\n'
             '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType='
             '"application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="model" ContentType='
             '"application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type='
            '"http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", model)


def pack(sizes: dict[str, tuple[float, float]], bed_x: float, bed_y: float,
         gap: float = 4.0, margin: float = 5.0) -> list[dict]:
    """Uklada prostokaty polkami. Zwraca plyty: {nazwa: (x, y, obrot90)}.

    (x, y) to srodek czesci na stole.
    """
    usable_x, usable_y = bed_x - 2 * margin, bed_y - 2 * margin
    items = []
    for name, (w, d) in sizes.items():
        rotated = d > w
        if rotated:
            w, d = d, w
        if w > usable_x or d > usable_y:
            raise ValueError(f"Czesc {name} ({w:.0f} x {d:.0f} mm) nie miesci sie na stole")
        items.append((name, w, d, rotated))
    items.sort(key=lambda it: (-it[2], -it[1], it[0]))
    plates: list[dict] = []
    shelves: list[list[dict]] = []          # polki kazdej plyty
    for name, w, d, rotated in items:
        for number, plate_shelves in enumerate(shelves):
            shelf = next((s for s in plate_shelves
                          if s["x"] + w <= usable_x and d <= s["d"]), None)
            if shelf is None:
                top = plate_shelves[-1]["y"] + plate_shelves[-1]["d"] + gap
                if top + d <= usable_y:
                    shelf = {"x": 0.0, "y": top, "d": d}
                    plate_shelves.append(shelf)
            if shelf is not None:
                break
        else:
            number = len(plates)
            shelf = {"x": 0.0, "y": 0.0, "d": d}
            shelves.append([shelf])
            plates.append({})
        plates[number][name] = (margin + shelf["x"] + w / 2, margin + shelf["y"] + d / 2, rotated)
        shelf["x"] += w + gap
    return plates
