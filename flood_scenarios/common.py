"""Shared filesystem and raster utilities."""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL_VERSION = "historical-v1"
NODATA = -32768.0

def utc_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".partial")
    partial.write_text(json.dumps(value, indent=2, allow_nan=False, default=str), encoding="utf-8")
    os.replace(partial, path)

def fingerprint(path):
    path = Path(path).resolve()
    s = path.stat()
    return {"path": str(path), "size": s.st_size, "mtime_ns": s.st_mtime_ns}

def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()[:24]

def windows(width, height, block=512):
    from rasterio.windows import Window
    for row in range(0, height, block):
        for col in range(0, width, block):
            yield Window(col, row, min(block, width-col), min(block, height-row))

def artifact(path, units="", title="", minimum=None, maximum=None):
    result = {"path": str(Path(path).resolve()), "units": units, "title": title}
    if minimum is not None: result["min"] = float(minimum)
    if maximum is not None: result["max"] = float(maximum)
    return result


def pluvial_engine_fingerprint():
    """Identify the actual native solver, independently of terrain/routing caches."""
    import importlib.util
    from importlib.metadata import version
    spec = importlib.util.find_spec('_richdem')
    if spec is None or not spec.origin:
        raise RuntimeError('The project RichDEM native solver is not installed.')
    path = Path(spec.origin)
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return {'package': 'richdem', 'version': version('richdem'),
            'binary_sha256': digest.hexdigest()}
