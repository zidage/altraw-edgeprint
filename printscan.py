"""Simulate the print and scanner on the two border strips, independently of the photo."""

from typing import NamedTuple
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from mark import COLUMNS, ROWS, preprint


class Material(NamedTuple):
    base: tuple
    ink: tuple
    fixed: tuple


MATERIALS = {
    "industrial": Material((12, 12, 13), (255, 178, 81), (193, 175, 145)),
    "technical": Material((17, 18, 20), (229, 228, 220), (183, 185, 184)),
    "metallic": Material((14, 15, 17), (189, 198, 207), (161, 170, 177)),
}
SCANS = ("off", "reflection", "transmission")


def transfer_bits(swath):
    """Two heater dots per axis on a three-dot pitch, trimmed at the last mark."""
    bits = np.zeros((ROWS * 3 - 1, COLUMNS * 3 - 1), dtype=bool)
    for row in (0, 1):
        for col in (0, 1):
            bits[row::3, col::3] = swath
    return bits


def impression(swath, width, height, material, rng):
    pitch = width / COLUMNS
    scale = max(2, math.ceil(15 / pitch))
    plate = Image.new("L", (width * scale, height * scale))
    draw = ImageDraw.Draw(plate)
    for col, row in zip(*np.nonzero(swath.T)):
        if material == "industrial":
            dx, dy = rng.normal(0, 0.038, 2)
            dx += 0.018 * (row - 4)
            radius = 0.49 + rng.normal(0, 0.014)
        else:
            dx = dy = 0
            # Nominal half-width = one heater dot. A small amount of resin spreads.
            radius = 1 / 3 + 0.055 + rng.normal(0, 0.009)
        x = (col + 0.5 + dx) * pitch * scale
        y = (height / 2 + (row - 4 + dy) * pitch) * scale
        r = radius * pitch * scale
        box = (round(x - r), round(y - r), round(x + r) - 1, round(y + r) - 1)
        if material == "industrial":
            draw.ellipse(box, 255)
        else:
            draw.rounded_rectangle(box, max(1, round(0.105 * pitch * scale)), 255)
    return plate.resize((width, height), Image.Resampling.BOX)


def linear(rgb):
    s = np.asarray(rgb, dtype=np.float32) / 255
    return np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4)


def srgb(light):
    light = np.clip(light, 0, 1)
    s = np.where(light <= 0.0031308, light * 12.92, 1.055 * light ** (1 / 2.4) - 0.055)
    return Image.fromarray(np.rint(255 * s).astype(np.uint8))


def scan_light(signal, pitch, scan, strength):
    """Spread linear irradiance over the scanner, with a narrow core and a weak tail."""
    if not 0 <= strength <= 2:
        raise ValueError("Scan strength must be between 0 and 2.")
    if scan == "off" or strength == 0:
        return signal
    # Keep the transmitted signal's dynamic range while filtering with Pillow's L kernels.
    peak = max(1.0, float(signal.max()))
    src = Image.fromarray(np.rint(signal * (255 / peak)).astype(np.uint8))
    weights = {
        "reflection": ((0.21, 0.17), (0.72, 0.028), (2.1, 0.009)),
        "transmission": ((0.24, 0.28), (0.83, 0.070), (2.5, 0.028)),
    }[scan]
    result = signal.copy()
    for radius, fraction in weights:
        blurred = src.filter(ImageFilter.GaussianBlur(radius * pitch))
        diffuse = np.asarray(blurred, dtype=np.float32) * (peak / 255)
        result += (diffuse - signal) * (strength * fraction)
    return result


def develop(swath, width, height, material, ink, scan, strength, rng, chart_right=None):
    stock = MATERIALS[material]
    pitch = width / COLUMNS
    fixed = np.asarray(preprint(width, height, chart_right), dtype=np.float32) / 255
    marks = np.asarray(impression(swath, width, height, material, rng), dtype=np.float32) / 255
    noise = rng.standard_normal(marks.shape, dtype=np.float32)
    if material == "metallic":
        # A brushed ribbon catches the scanner lamp in fine, short streaks.
        grain = Image.fromarray(np.clip(128 + 43 * noise, 0, 255).astype(np.uint8))
        streaks = grain.filter(ImageFilter.GaussianBlur((0.85 * pitch, 0.06 * pitch)))
        reflection = max(0, 1 - strength) if scan == "transmission" else 1
        variation = 0.065 * noise + (np.asarray(streaks, dtype=np.float32) - 128) / 92
        marks *= 1 + 0.025 * noise + reflection * variation
    else:
        marks *= 1 + noise * (0.048 if material == "industrial" else 0.025)
    # In the backlit variant the black mask has diffusing windows under the data.
    # Preprinted marks stay on the front and receive reflected light only.
    if scan == "transmission":
        marks *= 1 + 0.24 * strength
    marks = scan_light(marks, pitch, scan, strength)
    fixed = scan_light(fixed, pitch, "off" if scan == "off" else "reflection", strength)
    base = linear(stock.base)
    light = base + marks[..., None] * (linear(ink or stock.ink) - base)
    light += fixed[..., None] * (linear(stock.fixed) - base)
    surface = rng.standard_normal(marks.shape, dtype=np.float32) * 1.55
    light += linear(np.float32(stock.base) + surface[..., None]) - base
    return srgb(light)
