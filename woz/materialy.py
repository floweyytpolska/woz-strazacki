"""Pobieranie zdjec referencyjnych i wycinanie klatek z filmow."""
from __future__ import annotations

import csv
import subprocess
import urllib.request
from pathlib import Path

from . import narzedzia

PHOTOS = narzedzia.ROOT / "referencje" / "foto"
VIDEOS = narzedzia.ROOT / "referencje" / "video"


def download_list(csv_file: Path) -> None:
    """CSV z kolumnami: plik,url,strona,kategoria,uwagi. Istniejace pliki pomija."""
    PHOTOS.mkdir(parents=True, exist_ok=True)
    with csv_file.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            target = PHOTOS / Path(row["plik"]).name
            if target.is_file():
                continue
            request = urllib.request.Request(row["url"], headers={
                "User-Agent": "Mozilla/5.0 (compatible; fdm-model-tools)"})
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    data = response.read()
            except OSError as error:
                print(f"BLAD {target.name}: {error}")
                continue
            target.write_bytes(data)
            print(f"OK   {target.name} ({len(data) // 1024} kB)")


def frames(video: Path, every: float = 2.0, start: str | None = None,
           end: str | None = None) -> Path:
    """Klatka co `every` sekund do referencje/foto/<nazwa_filmu>/."""
    command = narzedzia.find_ffmpeg()
    if not command:
        raise SystemExit("Brak ffmpeg. Uruchom: python run.py narzedzia --instaluj ffmpeg")
    target = PHOTOS / video.stem
    target.mkdir(parents=True, exist_ok=True)
    args = ["-hide_banner", "-loglevel", "error"]
    if start:
        args += ["-ss", start]
    if end:
        args += ["-to", end]
    args += ["-i", str(video), "-vf", f"fps=1/{every}", "-q:v", "2", str(target / "k_%04d.jpg")]
    subprocess.run(command + args, check=True)
    print(f"{len(list(target.glob('*.jpg')))} klatek w {target}")
    return target
