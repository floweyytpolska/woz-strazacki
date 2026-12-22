"""Sprawdzenie plikow STL w PrusaSlicer z linii polecen."""
from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

from . import narzedzia

INI = narzedzia.ROOT / "config" / "slicer" / "fdm04.ini"


def _run(args: list[str]) -> subprocess.CompletedProcess:
    command = narzedzia.find_prusaslicer()
    if not command:
        raise SystemExit("Brak PrusaSlicer. Uruchom: python run.py narzedzia --instaluj")
    return subprocess.run(command + args, capture_output=True, text=True,
                          errors="replace", timeout=1800)


def info(model: Path) -> list[dict[str, str]]:
    """Wynik --info: jeden slownik na obiekt (3MF ma ich kilka)."""
    result = _run(["--info", str(model)])
    objects: list[dict[str, str]] = []
    for line in result.stdout.splitlines():
        if line.startswith("["):
            objects.append({})
            continue
        match = re.match(r"\s*([A-Za-z_ ]+?)\s*=\s*(.+?)\s*$", line)
        if match and objects:
            objects[-1][match.group(1)] = match.group(2)
    if not objects:
        raise RuntimeError(f"PrusaSlicer nie odczytal {model.name}: {result.stderr.strip()[-400:]}")
    return objects


def _slice(model: Path, out: Path, supports: bool) -> tuple[str, str]:
    args = ["--load", str(INI), "--export-gcode", "--output", str(out)]
    if supports:
        args += ["--support-material"]
    result = _run(args + [str(model)])
    log = result.stdout + result.stderr
    if result.returncode != 0 or not out.is_file():
        raise RuntimeError(f"PrusaSlicer nie pociol {model.name}: {log.strip()[-800:]}")
    return out.read_text(encoding="utf-8", errors="replace"), log


def _value(gcode: str, label: str) -> str:
    match = re.search(rf"^; {re.escape(label)} = (.+)$", gcode, re.MULTILINE)
    return match.group(1).strip() if match else "?"


def check(stl: Path, workdir: Path) -> dict:
    meta = info(stl)
    plain, log = _slice(stl, workdir / f"{stl.stem}.gcode", supports=False)
    supported, _ = _slice(stl, workdir / f"{stl.stem}_podpory.gcode", supports=True)
    grams = float(_value(plain, "total filament used [g]").replace("?", "0"))
    with_supports = float(_value(supported, "total filament used [g]").replace("?", "0"))
    warnings = [ln.strip() for ln in log.splitlines()
                if re.search(r"warn|error|empty layer|stability|repair", ln, re.IGNORECASE)]
    return {
        "plik": stl.name,
        "manifold": "yes" if all(m.get("manifold") == "yes" for m in meta) else "no",
        "bryly": sum(int(m.get("number_of_parts", "0")) for m in meta),
        "gramy": grams,
        "gramy_podpor": round(max(0.0, with_supports - grams), 2),
        "czas": _value(plain, "estimated printing time (normal mode)"),
        "uwagi": warnings,
    }


def check_folder(stl_dir: Path, report_file: Path) -> list[dict]:
    rows = []
    # katalog roboczy w projekcie, nie w /tmp: PrusaSlicer z Flathub ma wlasne /tmp
    with tempfile.TemporaryDirectory(dir=report_file.parent) as temp:
        for stl in sorted(stl_dir.glob("*.stl")):
            row = check(stl, Path(temp))
            rows.append(row)
            print(f"  {row['plik']}: manifold={row['manifold']} bryly={row['bryly']} "
                  f"{row['gramy']} g (+{row['gramy_podpor']} g podpor) {row['czas']}")
    lines = ["# Kontrola w PrusaSlicer", "",
             "| plik | manifold | bryly | filament [g] | podpory [g] | czas | uwagi |",
             "|---|---|---|---|---|---|---|"]
    lines += [f"| {r['plik']} | {r['manifold']} | {r['bryly']} | {r['gramy']} | "
              f"{r['gramy_podpor']} | {r['czas']} | {'; '.join(r['uwagi']) or '-'} |" for r in rows]
    report_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return rows
