"""Image ingestion: makes any uploaded image displayable in a browser and consistent with the
pixel grid the models see (EXIF rotation applied, 16-bit/medical images windowed to 8-bit)."""
from __future__ import annotations

import io
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from . import config

BROWSER_FORMATS = {"JPEG", "PNG", "WEBP", "BMP"}


def safe_name(name: str) -> str:
    stem = Path(name).stem
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._") or "image"
    return stem[:120]


def _to_8bit(img: Image.Image) -> Image.Image:
    """Window high bit-depth images (common for medical / scientific data) to 8 bit."""
    arr = np.asarray(img).astype(np.float64)
    lo, hi = np.percentile(arr, [0.5, 99.5])
    if hi <= lo:
        hi = lo + 1
    arr = np.clip((arr - lo) / (hi - lo) * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="L")


def ingest(data: bytes, original_name: str, project_dir: Path) -> dict:
    """Validate + normalise one upload; returns {filename, width, height}."""
    img = Image.open(io.BytesIO(data))
    img.load()
    fmt = img.format
    orientation = img.getexif().get(0x0112, 1)
    needs_rewrite = fmt not in BROWSER_FORMATS or orientation not in (None, 1)

    if orientation not in (None, 1):
        img = ImageOps.exif_transpose(img)
    if img.mode in ("I;16", "I;16B", "I;16L", "I", "F"):
        img = _to_8bit(img)
        needs_rewrite = True
    elif img.mode not in ("RGB", "L", "RGBA"):
        img = img.convert("RGBA" if "A" in img.mode or "transparency" in img.info else "RGB")
        needs_rewrite = True

    project_dir.mkdir(parents=True, exist_ok=True)
    stem = safe_name(original_name)
    ext = ".png" if needs_rewrite else {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp", "BMP": ".bmp"}[fmt]
    # unique by *stem* so YOLO/VOC label files (named after the stem) never collide
    taken = {p.stem for p in project_dir.iterdir()}
    base, i = stem, 1
    while stem in taken:
        stem = f"{base}_{i}"
        i += 1
    filename = stem + ext
    dest = project_dir / filename
    if needs_rewrite:
        img.save(dest, format="PNG")
    else:
        dest.write_bytes(data)
    return {"filename": filename, "width": img.width, "height": img.height}


def image_path(project_id: int, filename: str) -> Path:
    return config.IMAGES_DIR / str(project_id) / filename


def thumb_path(image_id: int) -> Path:
    return config.THUMBS_DIR / f"{image_id}.jpg"


def make_thumb(src: Path, image_id: int, size: int = 320) -> Path:
    dst = thumb_path(image_id)
    dst.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        im = im.convert("RGB")
        im.thumbnail((size, size))
        im.save(dst, "JPEG", quality=82)
    return dst


def load_rgb(path: Path) -> Image.Image:
    with Image.open(path) as im:
        return im.convert("RGB")
