"""A one-bit print swath and its visual simulation on a black border."""

from functools import lru_cache
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROWS = 9
COLUMNS = 481
BINS = 32
CHART_SPAN = 3 * BINS + 8

# Original 7-column, 9-row head instructions, written as xy pairs. Coordinates
# mark drop centres. Each segment emits one drop per step on its dominant axis.
HEAD = {
    "0": "02 20 40 62 66 48 28 06 02|16 52",
    "1": "12 30 38|18 58",
    "2": "01 10 50 61 63 07 08 68",
    "3": "01 10 50 61 63 54 24|54 65 67 58 18 07",
    "4": "58 50 40 05 06 66",
    "5": "60 00 04 14 23 53 64 67 58 18 07",
    "6": "60 30 03 07 18 58 67 65 54 14 05",
    "7": "00 60 62 28",
    "8": "01 10 50 61 63 54 14 03 01|14 05 07 18 58 67 65 54",
    "9": "08 38 65 61 50 10 01 03 14 54 63",
    "A": "08 03 30 63 68|05 65",
    "B": "08 00 50 61 63 54 04|54 65 67 58 08",
    "C": "61 50 10 01 07 18 58 67",
    "D": "00 40 62 66 48 08 00",
    "E": "60 00 08 68|04 54",
    "F": "60 00 08|04 54",
    "G": "61 50 10 01 07 18 58 67 64 34",
    "H": "00 08|04 64|60 68",
    "I": "10 50|30 38|18 58",
    "J": "20 60 67 58 18 07 06",
    "K": "00 08|60 04|24 68",
    "L": "00 08 68",
    "M": "08 00 34 60 68",
    "N": "08 00 68 60",
    "O": "01 10 50 61 67 58 18 07 01",
    "P": "08 00 50 61 63 54 04",
    "Q": "02 20 40 62 66 48 28 06 02|45 68",
    "R": "08 00 50 61 63 54 04|24 68",
    "S": "61 50 10 01 03 14 54 65 67 58 18 07",
    "T": "00 60|30 38",
    "U": "00 07 18 58 67 60",
    "V": "00 03 38 63 60",
    "W": "00 08 34 68 60",
    "X": "00 68|08 60",
    "Y": "00 34 60|34 38",
    "Z": "00 60 08 68",
    ".": "08",
    "-": "04 44",
    "/": "60 08",
    "+": "04 64|31 37",
    "_": "08 68",
    "(": "30 12 16 38",
    ")": "00 22 26 08",
    " ": "",
    ":": "02|06",
}


@lru_cache
def jet(ch):
    drops = set()
    for path in HEAD[ch].split("|"):
        pts = [tuple(map(int, xy)) for xy in path.split()]
        drops.update(pts)
        for (x, y), (u, v) in zip(pts, pts[1:]):
            n = max(abs(u - x), abs(v - y))
            drops.update(
                (round(x + (u - x) * i / n), round(y + (v - y) * i / n)) for i in range(1, n)
            )
    advance = {".": 3, ":": 3, "-": 7, " ": 5, "(": 6, ")": 6}.get(ch, 9)
    return advance, sorted(drops)


def label_width(text):
    return sum(jet(ch)[0] for ch in text) - 2 if text else 0


def label(swath, x, text):
    if x < 0 or x + label_width(text) > COLUMNS:
        raise ValueError("Text exceeds the print width.")
    for ch in text:
        step, drops = jet(ch)
        for col, row in drops:
            swath[row, x + col] = True
        x += step


def histogram(image):
    """Return the number of drops in each stack. An empty bin stays blank."""
    y = image.convert("L", (0.2126, 0.7152, 0.0722, 0))
    counts = np.asarray(y.histogram()).reshape(BINS, -1).sum(axis=1)
    height = np.rint(ROWS * np.sqrt(counts / counts.max()))
    return np.maximum(counts > 0, height).astype(int)


def chart(swath, right, heights):
    """Two identical strokes per bin plus one blank column for separation."""
    start = right - 3 * BINS - 3
    for i, height in enumerate(heights):
        x = start + i * 3
        swath[ROWS - height :, x : x + 2] = True


def bracket_mask(width, height, right):
    """Continuous, preprinted brackets, independent of the inkjet pattern."""
    pitch = width / COLUMNS
    factor = 4
    mask = Image.new("L", (width * factor, height * factor))
    draw = ImageDraw.Draw(mask)
    for x, step in ((right - CHART_SPAN, 1), (right, -1)):
        thick = max(1, round(0.85 * pitch * factor))
        outer = round((x + 0.5) * pitch * factor - step * thick / 2)
        cap = outer + step * round(3.1 * pitch * factor)
        top = round((height / 2 - 5.1 * pitch) * factor)
        bottom = height * factor - 1 - top
        left, edge = sorted((outer, cap))
        spine = left if step == 1 else edge - thick + 1
        draw.rectangle((spine, top, spine + thick - 1, bottom), 255)
        draw.rectangle((left, top, edge, top + thick - 1), 255)
        draw.rectangle((left, bottom - thick + 1, edge, bottom), 255)
    return mask.resize((width, height), Image.Resampling.BOX)


def register(top):
    a = np.zeros((ROWS, COLUMNS), dtype=bool)
    mid = COLUMNS // 2
    a[-1, mid - 3 : mid + 4] = True
    a[-5:, mid] = True
    return a if top else a[::-1].copy()


def upper(camera, iso):
    a = register(True)
    if label_width(camera) > 222:
        raise ValueError("Camera name exceeds the space before the centre mark.")
    label(a, 10, camera)
    x = COLUMNS - 10 - label_width(iso)
    label(a, x, iso)
    x -= label_width("ISO") + 6
    label(a, x, "ISO")
    # Mark the nearest third stop. A short end line replaces the pointer outside the scale.
    start = x - 62
    for i in range(25):
        a[-(4 if i % 3 == 0 else 2) :, start + 2 * i] = True
    stop = 3 * math.log2(int(iso) / 100)
    x = start + 2 * min(24, max(0, round(stop)))
    a[:3, x] = True
    if 0 <= stop <= 24:
        a[0, x - 2 : x + 3] = True
        a[1, x - 1 : x + 2] = True
    return a


def lower(fields, heights, ident):
    a = register(False)
    text = "   ".join(fields)
    if label_width(text) > 222:
        raise ValueError("Exposure settings exceed the space before the centre mark.")
    label(a, 10, text)
    right = COLUMNS - 11
    if ident:
        x = right + 1 - label_width(ident)
        label(a, x, ident)
        # Folded page for the four digits from the file name.
        x -= 12
        a[:, x] = True
        a[0, x : x + 5] = True
        a[1, x + 5] = True
        a[2:, x + 6] = True
        a[8, x : x + 7] = True
        a[4, x + 2 : x + 5] = True
        a[6, x + 2 : x + 4] = True
        right = x - 13
    chart(a, right, heights)
    return a, right


def develop(swath, width, height, color, rng):
    """Render only the on/off decisions already present in the binary swath."""
    pitch = width / COLUMNS
    scale = max(2, math.ceil(14 / pitch))
    plate = Image.new("L", (width * scale, height * scale))
    draw = ImageDraw.Draw(plate)
    for col, row in zip(*np.nonzero(swath.T)):
        dx, dy = rng.normal(0, 0.038, 2)
        x = (col + 0.5 + dx + 0.018 * (row - 4)) * pitch * scale
        y = (height / 2 + (row - 4 + dy) * pitch) * scale
        r = (0.502 + rng.normal(0, 0.014)) * pitch * scale
        draw.ellipse((round(x - r), round(y - r), round(x + r), round(y + r)), 255)
    mask = plate.resize((width, height), Image.Resampling.LANCZOS)

    def bleed(radius):
        blurred = mask.filter(ImageFilter.GaussianBlur(radius * pitch))
        return np.asarray(blurred, dtype=np.float32) / 255

    a = bleed(0.07) + 0.17 * bleed(0.47) + 0.055 * bleed(1.2)
    a *= rng.standard_normal((height, width), dtype=np.float32) * 0.038 + 0.96
    base = rng.standard_normal((height, width), dtype=np.float32) * 1.55 + 12
    result = np.empty((height, width, 3), dtype=np.uint8)
    for k, tone in enumerate(color):
        result[:, :, k] = np.clip(base + (k == 2) + a * (tone - 12), 0, 255)
    return Image.fromarray(result)
