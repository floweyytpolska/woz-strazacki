"""`python run.py test` - sprawdza caly lancuch na bryle testowej.

Uruchom po przeniesieniu projektu na inny komputer (Linux albo Windows Server).
"""
from __future__ import annotations

import json
import math
import subprocess
import tempfile
from pathlib import Path

from . import materialy, mierz, narzedzia, slicer

ROOT = narzedzia.ROOT
CONFIG = ROOT / "config" / "wozy" / "test_bryla.toml"
OUT = ROOT / "out" / "test_bryla"


def _homography() -> str:
    def shoot(x, z):                          # dowolne, ale znane przeksztalcenie
        w = 0.00004 * x - 0.00002 * z + 1
        return [(0.21 * x + 0.02 * z + 140) / w, (-0.01 * x - 0.22 * z + 900) / w]

    reference = [(0, 0), (0, 1075), (3900, 0), (3900, 1075)]
    spec = {"odniesienie": [[shoot(*p), list(p)] for p in reference],
            "zmierz": {"a": shoot(1000, 3000), "b": shoot(5200, 3000)},
            "odcinki": [["a", "b"]]}
    with tempfile.TemporaryDirectory() as temp:
        file = Path(temp) / "pomiar.json"
        file.write_text(json.dumps(spec), encoding="utf-8")
        result = mierz.measure(file)
    assert math.isclose(result["odcinki_mm"]["a-b"], 4200, abs_tol=2), result
    return f"odcinek 4200 mm -> {result['odcinki_mm']['a-b']} mm"


def _build(run) -> str:
    run.build(str(CONFIG))
    report = json.loads((OUT / "kontrola.json").read_text(encoding="utf-8"))
    assert report["ok"], "kontrola siatki: patrz out/test_bryla/kontrola.json"
    return f"{len(report['czesci'])} czesci szczelnych, bez przenikania"


def _slicer() -> str:
    rows = slicer.check_folder(OUT / "stl", OUT / "slicer.md")
    bad = [r["plik"] for r in rows if r["manifold"] != "yes"]
    assert not bad, f"nie-manifold wg PrusaSlicer: {bad}"
    supports = sum(r["gramy_podpor"] for r in rows)
    assert supports < 0.5, f"podpory {supports:.2f} g"
    for group in ([OUT / "calosc_zlozona.3mf"], sorted(OUT.glob("plyta_*.3mf"))):
        objects = [o for threemf in group for o in slicer.info(threemf)]
        assert len(objects) == len(rows), f"3MF: {len(objects)} obiektow zamiast {len(rows)}"
        assert all(o.get("manifold") == "yes" for o in objects), "3MF: obiekt nie-manifold"
    return f"{len(rows)} STL manifold, podpory {supports:.2f} g, 3MF maja {len(rows)} obiektow"


def _camera() -> str:
    command = narzedzia.find_blender() + ["-b", "--factory-startup", "--python-exit-code", "1",
                                          "--python", str(ROOT / "testy" / "test_kamera.py"),
                                          "--", str(OUT)]
    result = subprocess.run(command, capture_output=True, text=True, errors="replace")
    lines = [ln for ln in result.stdout.splitlines() if ln.startswith("TEST")]
    assert result.returncode == 0, "\n".join(lines) or result.stdout[-1500:]
    return lines[0].removeprefix("TEST kamera: ")


def _coupon(run) -> str:
    run.blender("kupon", str(ROOT / "out" / "kupon"))
    for stl in (ROOT / "out" / "kupon" / "stl").glob("*.stl"):
        assert all(o.get("manifold") == "yes" for o in slicer.info(stl)), stl.name
    return "out/kupon/kupon.3mf"


def _frames() -> str:
    command = narzedzia.find_ffmpeg()
    if not command:
        return "pominiete (brak ffmpeg)"
    with tempfile.TemporaryDirectory() as temp:
        video = Path(temp) / "_test_klatek.mp4"
        subprocess.run(command + ["-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                                  "testsrc=duration=4:size=320x240:rate=10", "-c:v", "mpeg4",
                                  str(video)], check=True)
        target = materialy.frames(video, every=1.0)
        count = len(list(target.glob("*.jpg")))
        for frame in target.glob("*.jpg"):
            frame.unlink()
        target.rmdir()
    assert count >= 3, f"klatek: {count}"
    return f"{count} klatki z 4 s filmu"


def main(run) -> bool:
    steps = [("homografia", _homography), ("budowa", lambda: _build(run)),
             ("slicer", _slicer), ("kamera", _camera), ("kupon", lambda: _coupon(run)),
             ("klatki", _frames)]
    lines, ok = [], True
    for name, step in steps:
        try:
            lines.append(f"[OK]    {name}: {step()}")
        except (AssertionError, RuntimeError, SystemExit, OSError,
                subprocess.CalledProcessError) as error:
            lines.append(f"[BLAD]  {name}: {error}")
            ok = False
    print("\n" + "\n".join(lines))
    return ok
