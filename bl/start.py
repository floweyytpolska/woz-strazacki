"""Punkt wejscia w Blenderze:
blender -b --factory-startup --python bl/start.py -- <polecenie> <argumenty>
(wywoluje to run.py, recznie nie trzeba).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True

import bpy  # noqa: E402

from bl import budowa, czopy, geom, kontrola, nakladka, obraz, render  # noqa: E402
from woz import siatki  # noqa: E402


def _model_bounds():
    boxes = [geom.bounds(o) for o in bpy.context.scene.objects if o.type == "MESH"]
    lo = [min(b[0][i] for b in boxes) for i in range(3)]
    hi = [max(b[1][i] for b in boxes) for i in range(3)]
    return lo, hi


def buduj(config: str, out: str):
    report = budowa.run(Path(config), Path(out))
    print("Wymiary modelu [mm]:", report["wymiary_modelu_mm"])
    for name, row in report["czesci"].items():
        mesh, walls = row["siatka"], row["scianki"]
        layout = report["ulozenie"][name]["wybrane"]
        print(f"  {'OK ' if row['ok'] else 'ZLE'} {name:14s} skorupy={mesh['skorupy']} "
              f"otwarte={mesh['krawedzie_otwarte']} przeciecia={mesh['przeciecia_scian']} "
              f"cienkie={walls['cienkie_procent']}% min={walls['min_mm']} "
              f"dol={layout['dol']} podpory={layout['podpory_mm2']} mm2")
    for first, second, volume in report["przenikanie"]:
        print(f"  ZLE przenikanie: {first} / {second} = {volume} mm3")
    print("Kontrola:", "OK" if report["ok"] else "SA BLEDY (patrz kontrola.json)")


def rendery(blend: str, out: str, *views):
    bpy.ops.wm.open_mainfile(filepath=blend)
    lo, hi = _model_bounds()
    render.standard_views(lo, hi, Path(out), views=list(views) or None)


def nakladka_(blend: str, points: str, out: str, *fits):
    for fit_file in fits:
        bpy.ops.wm.open_mainfile(filepath=blend)
        result = nakladka.overlay(Path(fit_file), Path(points), Path(out), ROOT)
        print(f"{Path(fit_file).name}: blad RMS {result['blad_px']} px, "
              f"punkty {json.dumps(result['bledy_punktow_px'])}")


def siatka(photo: str, out: str, step: str):
    width, height = obraz.grid(Path(photo), Path(out), int(step))
    print(f"{out} ({width} x {height} px)")


def kupon(out: str):
    geom.reset_scene()
    plate, handle = czopy.fit_coupon()
    target = Path(out)
    parts = []
    for obj, offset in ((plate, (80, 100, 0)), (handle, (80, 100, 0))):
        report = kontrola.mesh_report(obj)
        if not report["ok"]:
            raise RuntimeError(f"Kupon {obj.name}: {report}")
        verts, tris = budowa.triangles(obj, obj.matrix_world)
        siatki.write_stl(target / "stl" / f"{obj.name}.stl", verts, tris)
        parts.append({"name": obj.name, "verts": verts, "tris": tris, "offset": offset})
    siatki.write_3mf(target / "kupon.3mf", parts)
    print(f"Kupon zapisany w {target}")


COMMANDS = {"buduj": buduj, "rendery": rendery, "nakladka": nakladka_,
            "siatka": siatka, "kupon": kupon}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    COMMANDS[args[0]](*args[1:])
