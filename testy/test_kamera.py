"""Test w Blenderze: czy dopasowanie kamery odtwarza znana kamere.

"Zdjecie" renderuje sam Blender z kamery o znanych parametrach (z przesunietym
kadrem), a wspolrzedne punktow liczy funkcja Blendera, nie nasz wzor. Potem
nakladka musi znalezc te sama kamere i pokryc sylwetke.

  blender -b --python testy/test_kamera.py -- <out/test_bryla>
"""
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
from mathutils import Vector  # noqa: E402

from bl import nakladka, obraz, render  # noqa: E402

W, H = 1600, 1067
TRUE_POSITION = Vector((-115.0, -165.0, 95.0))
TARGET = Vector((70.0, 0.0, 25.0))
LENS = 42.0


def main(model_dir: Path) -> None:
    work = model_dir / "test_kamery"
    work.mkdir(parents=True, exist_ok=True)
    points = json.loads((model_dir / "punkty.json").read_text(encoding="utf-8"))
    bpy.ops.wm.open_mainfile(filepath=str(model_dir / "model.blend"))

    render.setup(samples=8, transparent=True)
    render._world()
    render._sun()
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = W, H
    cam = render.camera()
    cam.location = TRUE_POSITION
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = (TRUE_POSITION - TARGET).to_track_quat("Z", "Y")
    cam.data.lens = LENS
    cam.data.shift_x, cam.data.shift_y = 0.06, -0.04
    cam.data.clip_start, cam.data.clip_end = 1.0, 1e5
    bpy.context.view_layer.update()
    scene.render.filepath = str(work / "zdjecie.png")
    bpy.ops.render.render(write_still=True)

    rng = random.Random(7)
    pixels = {}
    for name, point in points.items():
        co = world_to_camera_view(scene, cam, Vector(point))
        if 0 <= co.x <= 1 and 0 <= co.y <= 1:   # szum jak przy recznym wskazywaniu
            pixels[name] = [co.x * W + rng.uniform(-1.5, 1.5),
                            (1 - co.y) * H + rng.uniform(-1.5, 1.5)]
    fit_file = work / "syntetyczne.json"
    fit_file.write_text(json.dumps({"zdjecie": str(work / "zdjecie.png"), "punkty": pixels}),
                        encoding="utf-8")

    bpy.ops.wm.open_mainfile(filepath=str(model_dir / "model.blend"))
    result = nakladka.overlay(fit_file, model_dir / "punkty.json", work, ROOT)

    position_error = (Vector(result["position"]) - TRUE_POSITION).length
    distance = (TRUE_POSITION - TARGET).length
    true_focal = LENS / 36.0 * W
    focal_error = abs(result["focal_px"] - true_focal) / true_focal
    mask_a = obraz.load(work / "zdjecie.png")[..., 3] > 0.5
    mask_b = obraz.load(work / "syntetyczne_render.png")[..., 3] > 0.5
    iou = float(np.logical_and(mask_a, mask_b).sum() / np.logical_or(mask_a, mask_b).sum())
    print(f"TEST kamera: punktow {len(pixels)}, blad {result['blad_px']} px, "
          f"polozenie {100 * position_error / distance:.2f}%, "
          f"ogniskowa {100 * focal_error:.2f}%, pokrycie sylwetek {iou:.4f}")
    if result["blad_px"] > 2.0 or position_error / distance > 0.03 or iou < 0.985:
        raise SystemExit("TEST kamera: NIEZALICZONY")
    print("TEST kamera: OK")


if __name__ == "__main__":
    main(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
