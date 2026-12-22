"""Rendery Cycles (CPU, a GPU gdy jest) z widokow zgodnych ze zdjeciami."""
from __future__ import annotations

import math
import sys

import bpy
from mathutils import Vector

# nazwa: (azymut, elewacja) kamery w stopniach; przod wozu patrzy w -X
VIEWS = {
    "przod": (180, 0), "tyl": (0, 0), "bok_lewy": (270, 0), "bok_prawy": (90, 0),
    "skos_przod_lewy": (225, 18), "skos_tyl_prawy": (45, 22), "gora": (270, 89.9),
}


def setup(samples: int = 64, transparent: bool = False) -> str:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = samples >= 16
    scene.render.film_transparent = transparent
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    order = ("METAL",) if sys.platform == "darwin" else ("OPTIX", "CUDA", "HIP", "ONEAPI")
    for kind in order:
        try:
            prefs.compute_device_type = kind
            prefs.refresh_devices()
        except (TypeError, ValueError):
            continue
        usable = [d for d in prefs.devices if d.type == kind]
        if usable:
            for device in prefs.devices:
                device.use = device.type == kind
            scene.cycles.device = "GPU"
            return kind
    scene.cycles.device = "CPU"
    return "CPU"


def _world(strength: float = 0.55) -> None:
    world = bpy.data.worlds.get("tlo") or bpy.data.worlds.new("tlo")
    bpy.context.scene.world = world
    world.use_nodes = True
    node = world.node_tree.nodes["Background"]
    node.inputs["Color"].default_value = (0.8, 0.82, 0.85, 1)
    node.inputs["Strength"].default_value = strength


def _sun() -> None:
    if "slonce" in bpy.data.objects:
        return
    light = bpy.data.lights.new("slonce", "SUN")
    light.energy = 2.2
    light.angle = math.radians(12)
    obj = bpy.data.objects.new("slonce", light)
    obj.rotation_euler = (math.radians(45), math.radians(-30), math.radians(20))
    bpy.context.scene.collection.objects.link(obj)


def camera() -> bpy.types.Object:
    cam = bpy.data.objects.get("kamera")
    if cam is None:
        cam = bpy.data.objects.new("kamera", bpy.data.cameras.new("kamera"))
        bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.sensor_width = 36.0
    return cam


def aim(cam, lo, hi, azimuth: float, elevation: float, lens: float, aspect: float,
        margin: float = 1.08) -> None:
    """Ustawia kamere tak, by caly model wypelnil kadr."""
    centre = (Vector(lo) + Vector(hi)) / 2
    az, el = math.radians(azimuth), math.radians(elevation)
    back = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
    rot = back.to_track_quat("Z", "Y")
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = rot
    cam.data.lens = lens
    cam.data.shift_x = cam.data.shift_y = 0
    inverse = rot.to_matrix().transposed()
    tan_x = cam.data.sensor_width / (2 * lens)
    tan_y = tan_x / aspect
    distance = 0.0
    for i in range(8):
        corner = Vector(((hi if i & 1 else lo)[0], (hi if i & 2 else lo)[1],
                         (hi if i & 4 else lo)[2]))
        local = inverse @ (corner - centre)
        distance = max(distance, local.z + abs(local.x) / tan_x * margin,
                       local.z + abs(local.y) / tan_y * margin)
    cam.location = centre + back * distance
    cam.data.clip_start = 1.0
    cam.data.clip_end = distance * 4


def standard_views(lo, hi, out_dir, width: int = 1600, height: int = 1100,
                   samples: int = 48, views=None) -> list[str]:
    device = setup(samples)
    _world()
    _sun()
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.view_settings.view_transform = "AgX"
    cam = camera()
    written = []
    for name, (azimuth, elevation) in VIEWS.items():
        if views and name not in views:
            continue
        aim(cam, lo, hi, azimuth, elevation, 135.0, width / height)
        scene.render.filepath = str(out_dir / f"{name}.png")
        bpy.ops.render.render(write_still=True)
        written.append(name)
    print(f"Rendery ({device}): {', '.join(written)}")
    return written
