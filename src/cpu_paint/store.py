"""Download, verify and unpack files into the data directory."""
import hashlib
import os
import shutil
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from .catalog import ENGINE


class PaintError(Exception):
    """An error that is shown to the user without a traceback."""


def home():
    env = os.environ.get("CPU_PAINT_HOME")
    if env:
        return Path(env)
    base = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    return Path(base) / "cpu-paint"


def engine_dir():
    return home() / "engine" / ENGINE["version"]


def model_path(item):
    # The hash prefix keeps files of different revisions apart.
    return home() / "models" / f"{item['sha256'][:12]}-{item['name']}"


def _progress(name, done, total):
    if sys.stderr.isatty():
        print(f"\r{name}: {done / 1e6:.0f} / {total / 1e6:.0f} MB", end="", file=sys.stderr, flush=True)


def fetch(item, target, open_url=urllib.request.urlopen):
    """Download to a .part file, resume if possible, and move it into place only if the hash matches."""
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    have = part.stat().st_size if part.exists() else 0
    if have > item["size"]:
        part.unlink()
        have = 0
    try:
        if have < item["size"]:
            request = urllib.request.Request(item["url"], headers={"User-Agent": "cpu-paint"})
            if have:
                request.add_header("Range", f"bytes={have}-")
            with open_url(request, timeout=60) as response:
                resumed = have and response.status == 206
                have = have if resumed else 0
                with open(part, "ab" if resumed else "wb") as out:
                    while chunk := response.read(1 << 20):
                        out.write(chunk)
                        have += len(chunk)
                        _progress(target.name, have, item["size"])
            if sys.stderr.isatty():
                print(file=sys.stderr)
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        raise PaintError(f"download of {target.name} failed: {exc}. Run setup again to resume.") from exc
    if have < item["size"]:
        raise PaintError(f"download of {target.name} stopped early. Run setup again to resume.")
    digest = hashlib.sha256()
    with open(part, "rb") as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    if digest.hexdigest() != item["sha256"]:
        part.unlink()
        raise PaintError(f"{target.name} has the wrong SHA-256 and was deleted")
    os.replace(part, target)


def install_engine():
    target = engine_dir()
    if (target / "sd-cli").exists():
        return False
    archive = home() / "engine" / f"{ENGINE['version']}.zip"
    fetch({**ENGINE, "name": archive.name}, archive)
    temp = target.with_name(target.name + ".tmp")
    shutil.rmtree(temp, ignore_errors=True)
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(temp)
    if not (temp / "sd-cli").exists():
        raise PaintError("the engine archive does not contain sd-cli")
    (temp / "sd-cli").chmod(0o755)
    os.replace(temp, target)
    archive.unlink()
    return True


def install_model(model):
    fresh = False
    for item in model["files"].values():
        if not model_path(item).exists():
            fetch(item, model_path(item))
            fresh = True
    return fresh


def missing(model):
    """Bytes that still have to be downloaded for this model, including the engine."""
    size = 0 if (engine_dir() / "sd-cli").exists() else ENGINE["size"]
    return size + sum(i["size"] for i in model["files"].values() if not model_path(i).exists())
