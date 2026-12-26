"""Print a digital camera record on a rounded black surround. Output is an sRGB PNG."""

import argparse
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import NamedTuple

import numpy as np
from PIL import Image, ImageCms, ImageDraw, ImageOps

from mark import HEAD, upper, lower, histogram, bracket_mask, preprint
from printscan import MATERIALS, SCANS, develop, transfer_bits

SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
COLORS = {"amber": (255, 178, 81), "bone": (232, 227, 199), "ice": (163, 224, 235)}


def exiftool(path, *args):
    return subprocess.check_output(
        ["exiftool", *args, str(path.resolve())], env={**os.environ, "LC_ALL": "C"}
    )


def metadata(path):
    fields = ["Make", "Model", "ISO", "FocalLength", "ExposureTime", "FNumber", "Orientation"]
    return json.loads(exiftool(path, "-json", "-n", *("-" + f for f in fields)))[0]


def photo(path, preview, tags):
    source = io.BytesIO(exiftool(path, "-b", "-" + preview)) if preview else path
    if preview and not source.getvalue():
        raise ValueError(f"{path} has no {preview}")
    if not preview:
        with path.open("rb") as f:
            header = f.read(26)
        if header.startswith(b"\x89PNG") and (len(header) < 25 or header[24] != 8):
            raise ValueError("Use an 8-bit PNG for this demo.")
    with Image.open(source) as im:
        if im.mode != "RGB" or im.format not in ("JPEG", "PNG"):
            raise ValueError("Use an 8-bit RGB JPEG or PNG or specify an embedded JPEG.")
        if preview:
            im.getexif()[274] = int(tags.get("Orientation", 1))
        data = im.info.get("icc_profile")
        result = ImageOps.exif_transpose(im)
        if data:
            result = ImageCms.profileToProfile(
                result, ImageCms.ImageCmsProfile(io.BytesIO(data)), SRGB
            )
        result.info.clear()
        return result


def settings(tags):
    make = str(tags.get("Make", "")).upper().strip()
    model = str(tags.get("Model", "")).upper().strip()
    if not model or not tags.get("ISO") or int(tags["ISO"]) <= 0:
        raise ValueError("No model or ISO. Supply the original file with --metadata.")
    camera = model if not make or model.startswith(make.split()[0]) else make + " " + model
    camera = " ".join(camera.split())
    unknown = set(camera) - HEAD.keys()
    if unknown:
        raise ValueError(f"Unsupported camera characters: {unknown}")
    bottom = []
    if tags.get("FocalLength"):
        bottom.append(f"{tags['FocalLength']:.5g}MM")
    if tags.get("FNumber"):
        bottom.append(f"F{tags['FNumber']:g}")
    if tags.get("ExposureTime"):
        t = tags["ExposureTime"]
        inverse = round(1 / t)
        speed = (
            f"1/{inverse}"
            if t < 1 and abs(t * inverse - 1) < 0.005
            else f"{t:.5f}".rstrip("0").rstrip(".")
        )
        bottom.append(speed + "S")
    return camera, str(int(tags["ISO"])), bottom


class Pattern(NamedTuple):
    top: np.ndarray
    bottom: np.ndarray
    chart_right: int


def swaths(im, tags, filename, index=True):
    camera, iso, fields = settings(tags)
    match = re.search(r"([0-9]{4})$", Path(filename).stem)
    ident = match[1] if index and match else ""
    bottom, right = lower(fields, histogram(im), ident)
    return Pattern(upper(camera, iso), bottom, right)


def frame(im, bands, ink=None, *, material="technical", scan="reflection", strength=1.0):
    w, h = im.size
    if w < 600:
        raise ValueError("The demo needs at least 600 image pixels across.")
    side = round(w * 0.021)
    width = w + side * 2
    band = round(width * 0.058)
    base = MATERIALS[material].base
    rng = np.random.default_rng(2718)
    out = Image.new("RGB", (width, h + 2 * band))
    sides = Image.fromarray(
        np.clip(
            rng.standard_normal((h, side * 2, 1), dtype=np.float32) * 1.55 + np.float32(base),
            0,
            255,
        ).astype("uint8")
    )
    out.paste(sides.crop((0, 0, side, h)), (0, band))
    out.paste(sides.crop((side, 0, side * 2, h)), (side + w, band))
    for y, swath, right in ((0, bands.top, None), (h + band, bands.bottom, bands.chart_right)):
        strip = develop(
            swath, width, band, material, COLORS[ink] if ink else None, scan, strength, rng, right
        )
        out.paste(strip, (0, y))
    out.paste(im, (side, band))
    r = max(1, round(min(w, h) * 0.023))
    corner = Image.new("L", (r * 4, r * 4))
    ImageDraw.Draw(corner).ellipse((0, 0, 8 * r - 1, 8 * r - 1), 255)
    mask = corner.resize((r, r), Image.Resampling.LANCZOS)
    for right in [False, True]:
        for bottom in [False, True]:
            x = side + (w - r if right else 0)
            y = band + (h - r if bottom else 0)
            m = ImageOps.mirror(mask) if right else mask
            if bottom:
                m = ImageOps.flip(m)
            out.paste(base, (x, y, x + r, y + r), ImageOps.invert(m))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, help="8-bit sRGB JPEG/PNG or RAW with --preview")
    parser.add_argument("out", type=Path, help="new .png file")
    parser.add_argument(
        "--metadata", type=Path, help="Take camera EXIF and file number from this original"
    )
    parser.add_argument(
        "--preview",
        choices=["JpgFromRaw", "PreviewImage"],
        help="Extract this embedded JPEG using ExifTool",
    )
    parser.add_argument(
        "--dots", type=Path, help="Write both one-bit print swaths to a new directory"
    )
    parser.add_argument("--ink", choices=list(COLORS), help="Override the variable print colour")
    parser.add_argument("--material", choices=list(MATERIALS), default="technical")
    parser.add_argument("--scan", choices=SCANS, default="reflection")
    parser.add_argument(
        "--scan-strength", type=float, default=1.0, help="Optical effect from 0 to 2"
    )
    parser.add_argument("--no-index", action="store_true")
    parser.add_argument("--width", type=int, help="Resize image area to this width before marking")
    a = parser.parse_args()
    if a.out.suffix.lower() != ".png" or a.out.exists():
        parser.error("Choose a new .png path, existing files are never replaced.")
    if a.preview and a.metadata:
        parser.error("Use the RAW itself for EXIF when extracting its preview.")
    original = a.metadata or a.image
    tags = metadata(original)
    im = photo(a.image, a.preview, tags)
    if a.width is not None:
        if a.width < 600 or a.width > im.width:
            parser.error(f"Choose an image width of 600 to {im.width} pixels.")
        im = im.resize(
            (a.width, max(1, round(im.height * a.width / im.width))), Image.Resampling.LANCZOS
        )
    bands = swaths(im, tags, original, not a.no_index)
    out = frame(im, bands, a.ink, material=a.material, scan=a.scan, strength=a.scan_strength)
    if a.dots:
        a.dots.mkdir()
        height = (out.height - im.height) // 2
        for name, band, right in (
            ("top", bands.top, None),
            ("bottom", bands.bottom, bands.chart_right),
        ):
            Image.fromarray(band).save(a.dots / (name + ".png"))
            preprint(out.width, height, right).save(a.dots / (name + "-fixed.png"))
            if a.material != "industrial":
                Image.fromarray(transfer_bits(band)).save(a.dots / (name + "-transfer.png"))
        bracket_mask(out.width, height, bands.chart_right).save(a.dots / "brackets.png")
    with a.out.open("xb") as f:
        out.save(f, format="PNG", icc_profile=SRGB.tobytes())
    print(a.out, out.size, settings(tags))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
