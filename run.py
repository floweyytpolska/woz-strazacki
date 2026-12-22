#!/usr/bin/env python3
"""Jeden punkt startowy projektu (Linux i Windows).

  python run.py narzedzia [--instaluj [blender prusaslicer ffmpeg yt-dlp]]
  python run.py test
  python run.py wszystko config/wozy/test_bryla.toml
  python run.py buduj|slicer|rendery <konfiguracja.toml>
  python run.py nakladka <konfiguracja.toml> <dopasowanie.json> ...
  python run.py siatka <zdjecie> [--krok 100]
  python run.py mierz <pomiar.json>
  python run.py kupon
  python run.py pobierz <lista.csv>
  python run.py klatki <film> [--co 2] [--od 0:10] [--do 1:00]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from woz import materialy, mierz, narzedzia, samotest, slicer  # noqa: E402

OUT = ROOT / "out"


def blender(*args: str) -> None:
    command = narzedzia.find_blender()
    if not command:
        raise SystemExit("Brak Blendera. Uruchom: python run.py narzedzia --instaluj")
    full = command + ["-b", "--factory-startup", "--python-exit-code", "1",
                      "--python", str(ROOT / "bl" / "start.py"), "--", *args]
    if subprocess.run(full).returncode != 0:
        raise SystemExit("Blender zakonczyl sie bledem (patrz log wyzej)")


def out_dir(config: str) -> Path:
    return OUT / Path(config).stem


def build(config: str) -> None:
    blender("buduj", str(Path(config).resolve()), str(out_dir(config)))


def check_slicer(config: str) -> None:
    out = out_dir(config)
    slicer.check_folder(out / "stl", out / "slicer.md")
    print(f"Raport: {out / 'slicer.md'}")


def renders(config: str, views: list[str]) -> None:
    out = out_dir(config)
    blender("rendery", str(out / "model.blend"), str(out / "rendery"), *views)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    tools = sub.add_parser("narzedzia")
    tools.add_argument("--instaluj", nargs="*", default=None)
    for name in ("wszystko", "buduj", "slicer"):
        sub.add_parser(name).add_argument("config")
    views = sub.add_parser("rendery")
    views.add_argument("config")
    views.add_argument("widoki", nargs="*")
    overlay = sub.add_parser("nakladka")
    overlay.add_argument("config")
    overlay.add_argument("dopasowania", nargs="+")
    grid = sub.add_parser("siatka")
    grid.add_argument("zdjecie")
    grid.add_argument("--krok", type=int, default=100)
    sub.add_parser("mierz").add_argument("plik")
    sub.add_parser("kupon")
    sub.add_parser("test")
    sub.add_parser("pobierz").add_argument("lista")
    video = sub.add_parser("klatki")
    video.add_argument("film")
    video.add_argument("--co", type=float, default=2.0)
    video.add_argument("--od")
    video.add_argument("--do")
    args = parser.parse_args()

    if args.command == "narzedzia":
        wanted = args.instaluj
        if wanted == []:
            wanted = ["blender", "prusaslicer"]
        sys.exit(0 if narzedzia.report(wanted) else 1)
    elif args.command == "buduj":
        build(args.config)
    elif args.command == "slicer":
        check_slicer(args.config)
    elif args.command == "rendery":
        renders(args.config, args.widoki)
    elif args.command == "wszystko":
        build(args.config)
        check_slicer(args.config)
        renders(args.config, [])
    elif args.command == "nakladka":
        out = out_dir(args.config)
        blender("nakladka", str(out / "model.blend"), str(out / "punkty.json"),
                str(out / "nakladki"), *[str(Path(f).resolve()) for f in args.dopasowania])
    elif args.command == "siatka":
        photo = Path(args.zdjecie).resolve()
        blender("siatka", str(photo), str(OUT / "siatki" / f"{photo.stem}.png"), str(args.krok))
    elif args.command == "mierz":
        print(json.dumps(mierz.measure(Path(args.plik)), indent=1, ensure_ascii=False))
    elif args.command == "kupon":
        blender("kupon", str(OUT / "kupon"))
    elif args.command == "test":
        sys.exit(0 if samotest.main(sys.modules[__name__]) else 1)
    elif args.command == "pobierz":
        materialy.download_list(Path(args.lista))
    elif args.command == "klatki":
        materialy.frames(Path(args.film).resolve(), args.co, args.od, args.do)


if __name__ == "__main__":
    main()
