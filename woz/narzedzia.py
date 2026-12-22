"""Wyszukiwanie i instalacja narzedzi: Blender, PrusaSlicer, ffmpeg, yt-dlp.

Dziala na zwyklym Pythonie 3.11+, bez dodatkowych pakietow. Programy
pobierane sa tylko z oficjalnych zrodel do katalogu tools/ (wersje portable),
a sumy SHA-256 sa sprawdzane, gdy zrodlo je publikuje.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
DOWNLOADS = TOOLS / "_pobrane"
WIN = os.name == "nt"
BLENDER_SERIES = "5.3"
USER_AGENT = {"User-Agent": "fdm-model-tools"}


def load_env(path: Path = ROOT / ".env") -> dict[str, str]:
    """Czyta .env (KLUCZ=wartosc). Wartosci nie sa nigdzie wypisywane."""
    values: dict[str, str] = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def _setting(name: str) -> str | None:
    return os.environ.get(name) or load_env().get(name) or None


def _version_key(path: Path) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", str(path)))


def _newest(paths) -> Path | None:
    found = [p for p in paths if p.is_file()]
    return max(found, key=_version_key) if found else None


# ---------------------------------------------------------------- wyszukiwanie

def find_blender() -> list[str] | None:
    forced = _setting("BLENDER_BIN")
    if forced:
        return [forced]
    exe = "blender.exe" if WIN else "blender"
    local = _newest(TOOLS.glob(f"blender-*/{exe}"))
    if local:
        return [str(local)]
    on_path = shutil.which("blender")
    if on_path:
        return [on_path]
    if WIN:
        base = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        installed = _newest((base / "Blender Foundation").glob("Blender */blender.exe"))
        if installed:
            return [str(installed)]
    return _flatpak("org.blender.Blender", "blender")


def find_prusaslicer() -> list[str] | None:
    forced = _setting("PRUSASLICER_BIN")
    if forced:
        return [forced]
    if WIN:
        local = _newest(TOOLS.glob("prusaslicer-*/**/prusa-slicer-console.exe"))
        if local:
            return [str(local)]
    for name in ("prusa-slicer-console", "prusa-slicer"):
        on_path = shutil.which(name)
        if on_path:
            return [on_path]
    if WIN:
        base = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        installed = _newest(base.glob("Prusa3D/*/prusa-slicer-console.exe"))
        if installed:
            return [str(installed)]
    return _flatpak("com.prusa3d.PrusaSlicer", "prusa-slicer")


def find_ffmpeg() -> list[str] | None:
    forced = _setting("FFMPEG_BIN")
    if forced:
        return [forced]
    exe = "ffmpeg.exe" if WIN else "ffmpeg"
    local = _newest(TOOLS.glob(f"ffmpeg*/**/{exe}"))
    if local:
        return [str(local)]
    on_path = shutil.which("ffmpeg")
    return [on_path] if on_path else None


def find_ytdlp() -> list[str] | None:
    forced = _setting("YTDLP_BIN")
    if forced:
        return [forced]
    exe = "yt-dlp.exe" if WIN else "yt-dlp"
    local = TOOLS / "yt-dlp" / exe
    if local.is_file():
        return [str(local)]
    on_path = shutil.which("yt-dlp")
    return [on_path] if on_path else None


def _flatpak(app_id: str, command: str) -> list[str] | None:
    if WIN or not shutil.which("flatpak"):
        return None
    probe = subprocess.run(["flatpak", "info", app_id], capture_output=True)
    if probe.returncode != 0:
        return None
    return ["flatpak", "run", f"--command={command}", app_id]


# ---------------------------------------------------------------- pobieranie

def _get(url: str, timeout: int = 60) -> bytes:
    request = urllib.request.Request(url, headers=USER_AGENT)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def _download(url: str, dest: Path, sha256: str | None) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    partial = dest.with_name(dest.name + ".part")
    request = urllib.request.Request(url, headers=USER_AGENT)
    print(f"Pobieram {url}")
    with urllib.request.urlopen(request, timeout=120) as response, partial.open("wb") as out:
        while chunk := response.read(1 << 20):
            out.write(chunk)
            digest.update(chunk)
    if sha256 and digest.hexdigest().lower() != sha256.lower():
        partial.unlink()
        raise RuntimeError(f"Zla suma SHA-256 pliku {dest.name}")
    print(f"  {partial.stat().st_size / 1e6:.1f} MB, SHA-256 "
          + ("zgodne" if sha256 else "NIE sprawdzone (brak sumy u zrodla)"))
    partial.replace(dest)
    return dest


def _extract(archive: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=False)
    if archive.name.endswith(".zip"):
        with zipfile.ZipFile(archive) as zf:
            zf.extractall(dest)
    else:
        with tarfile.open(archive) as tf:
            tf.extractall(dest, filter="data")


def _strip_single_dir(dest: Path) -> None:
    """Archiwum z jednym katalogiem w srodku: przenies jego zawartosc wyzej."""
    entries = list(dest.iterdir())
    if len(entries) == 1 and entries[0].is_dir():
        inner = entries[0].rename(dest / "_inner")
        for item in list(inner.iterdir()):
            item.rename(dest / item.name)
        inner.rmdir()


def _github_release(repo: str) -> dict:
    return json.loads(_get(f"https://api.github.com/repos/{repo}/releases/latest"))


def _asset_sha(asset: dict) -> str | None:
    digest = asset.get("digest") or ""
    return digest.split(":", 1)[1] if digest.startswith("sha256:") else None


def _install_from_asset(asset: dict, target: Path) -> None:
    archive = _download(asset["browser_download_url"], DOWNLOADS / asset["name"], _asset_sha(asset))
    _extract(archive, target)
    _strip_single_dir(target)
    archive.unlink()


def install_prusaslicer() -> None:
    if not WIN:
        print("Linux: PrusaSlicer nie ma oficjalnej paczki portable. Zainstaluj z repozytorium:\n"
              "  sudo pacman -S prusa-slicer\n"
              "albo z Flathub:\n"
              "  flatpak install flathub com.prusa3d.PrusaSlicer")
        return
    release = _github_release("prusa3d/PrusaSlicer")
    version = release["tag_name"].removeprefix("version_")
    asset = next(a for a in release["assets"] if a["name"] == f"PrusaSlicer-{version}.zip")
    _install_from_asset(asset, TOOLS / f"prusaslicer-{version}")


def install_blender() -> None:
    base = f"https://download.blender.org/release/Blender{BLENDER_SERIES}/"
    listing = _get(base).decode("utf-8", "replace")
    suffix = "windows-x64.zip" if WIN else "linux-x64.tar.xz"
    names = set(re.findall(rf"blender-{re.escape(BLENDER_SERIES)}\.\d+-{re.escape(suffix)}", listing))
    name = max(names, key=lambda n: _version_key(Path(n.split("-")[1])))
    version = name.split("-")[1]
    sums = _get(f"{base}blender-{version}.sha256").decode()
    sha = next(line.split()[0] for line in sums.splitlines() if line.strip().endswith(name))
    archive = _download(base + name, DOWNLOADS / name, sha)
    target = TOOLS / f"blender-{version}"
    _extract(archive, target)
    _strip_single_dir(target)
    archive.unlink()


def install_ffmpeg() -> None:
    if not WIN:
        print("Linux: sudo pacman -S ffmpeg")
        return
    # Wydania BtbN sa linkowane z oficjalnej strony ffmpeg.org/download.html
    release = _github_release("BtbN/FFmpeg-Builds")
    asset = next(a for a in release["assets"] if a["name"] == "ffmpeg-master-latest-win64-gpl.zip")
    _install_from_asset(asset, TOOLS / "ffmpeg")


def install_ytdlp() -> None:
    release = _github_release("yt-dlp/yt-dlp")
    name = "yt-dlp.exe" if WIN else "yt-dlp_linux"
    asset = next(a for a in release["assets"] if a["name"] == name)
    dest = TOOLS / "yt-dlp" / ("yt-dlp.exe" if WIN else "yt-dlp")
    _download(asset["browser_download_url"], dest, _asset_sha(asset))
    if not WIN:
        dest.chmod(0o755)


TOOLSET = {
    "blender": (find_blender, install_blender, "--version"),
    "prusaslicer": (find_prusaslicer, install_prusaslicer, "--help"),
    "ffmpeg": (find_ffmpeg, install_ffmpeg, "-version"),
    "yt-dlp": (find_ytdlp, install_ytdlp, "--version"),
}


def version_line(command: list[str], flag: str) -> str:
    try:
        result = subprocess.run(command + [flag], capture_output=True, text=True,
                                errors="replace", timeout=180)
    except (OSError, subprocess.TimeoutExpired) as error:
        return f"blad uruchomienia: {error}"
    lines = [ln.strip() for ln in (result.stdout + result.stderr).splitlines() if ln.strip()]
    return lines[0] if lines else f"kod {result.returncode}, brak wyjscia"


def report(install: list[str] | None = None) -> bool:
    """Wypisuje stan narzedzi; instaluje brakujace z listy `install`."""
    ok = True
    for name, (find, installer, flag) in TOOLSET.items():
        command = find()
        if not command and install and name in install:
            installer()
            command = find()
        if command:
            print(f"[OK]    {name}: {version_line(command, flag)}  <- {command[-1]}")
        else:
            required = name in ("blender", "prusaslicer")
            ok = ok and not required
            print(f"[BRAK]  {name}" + ("" if required else " (opcjonalne)"))
    return ok
