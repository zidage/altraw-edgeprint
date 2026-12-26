"""Exercise the print pattern separately from its appearance on the photo."""

import unittest

import numpy as np
from PIL import Image

from frame import frame, settings, swaths
from mark import (
    HEAD,
    BINS,
    ROWS,
    COLUMNS,
    CHART_SPAN,
    SCALE_START,
    bracket_mask,
    chart,
    histogram,
    jet,
    preprint,
    upper,
)
from printscan import MATERIALS, SCANS, scan_light, transfer_bits


class EdgeprintTest(unittest.TestCase):
    def setUp(self):
        self.tags = dict(
            Make="Sony", Model="ILCE-1M2", ISO=160, ExposureTime=0.00025, FNumber=2, FocalLength=28
        )
        self.im = Image.fromarray(
            np.random.default_rng(144).integers(0, 256, (480, 720, 3), dtype=np.uint8)
        )

    def test_tags_are_not_guessed(self):
        with self.assertRaises(ValueError):
            settings({"Model": "XYZ"})
        self.assertEqual(
            settings({"Model": "NIKON Z 8", "Make": "NIKON CORPORATION", "ISO": 800}),
            ("NIKON Z 8", "800", []),
        )
        self.assertEqual(settings(self.tags), ("SONY ILCE-1M2", "160", ["28MM", "F2", "1/4000S"]))
        self.assertEqual(settings(dict(self.tags, ExposureTime=0.3))[2][-1], "0.3S")

    def test_characters_use_only_seven_columns_and_nine_rows(self):
        for c in set(HEAD) - {" "}:
            self.assertTrue(jet(c)[1])
            self.assertTrue(all(0 <= x <= 6 and 0 <= y <= 8 for x, y in jet(c)[1]))

    def test_only_occupied_luma_bins_get_drops(self):
        im = Image.new("RGB", (1000, 100))
        im.paste("white", (0, 0, 192, 100))
        im.putpixel((500, 0), (128, 128, 128))
        expected = np.zeros(32, int)
        expected[[0, 16, 31]] = [9, 1, 4]
        np.testing.assert_array_equal(histogram(im), expected)

    def test_each_stack_has_two_strokes_and_one_clear_column_between_bins(self):
        a = np.zeros((ROWS, COLUMNS), dtype=bool)
        heights = np.arange(BINS) % (ROWS + 1)
        right = 450
        chart(a, right, heights)
        for i, h in enumerate(heights):
            x = right - 3 * BINS - 3 + 3 * i
            for j in (x, x + 1):
                np.testing.assert_array_equal(a[:, j], np.arange(ROWS) >= ROWS - h)
            self.assertFalse(a[:, x + 2].any())

    def test_centre_marks_and_scale_are_on_the_fixed_plate(self):
        top, bottom, _ = swaths(self.im, self.tags, "DSC_5567.jpg")
        for grid in (top, bottom):
            self.assertEqual(grid.shape, (9, 481))
            self.assertEqual(Image.fromarray(grid).mode, "1")
            self.assertFalse(grid[:, 236:245].any())
        face = np.asarray(preprint(1924, 112))
        foot = np.asarray(preprint(1924, 112, 411))
        self.assertTrue(face[:, 944:980].any())
        np.testing.assert_array_equal(face[:, 944:980], foot[::-1, 944:980])
        for i in range(25):
            self.assertTrue(face[70, (SCALE_START + 2 * i) * 4 + 2])
        for iso, step in [(50, 0), (100, 0), (3200, 15), (25600, 24), (3280000, 24)]:
            data = upper("A", str(iso))
            self.assertTrue(data[2, SCALE_START + 2 * step])
            self.assertFalse(data[3:, SCALE_START - 2 : SCALE_START + 51].any())

    def test_transfer_is_four_heater_dots_per_mark_with_clear_gaps(self):
        pattern = swaths(self.im, self.tags, "DSC_5567.jpg")
        for grid in pattern[:2]:
            bits = transfer_bits(grid)
            self.assertEqual(bits.shape, (26, 1442))
            self.assertEqual(Image.fromarray(bits).mode, "1")
            self.assertFalse(bits[2::3, :].any() or bits[:, 2::3].any())
            for row in (0, 1):
                for col in (0, 1):
                    np.testing.assert_array_equal(bits[row::3, col::3], grid)

    def test_scanner_spreads_light_locally_and_leaves_blank_areas_dark(self):
        mark = np.zeros((101, 101), dtype=np.float32)
        mark[47:54, 47:54] = 1
        reflected = scan_light(mark, 6, "reflection", 1)
        transmitted = scan_light(mark, 6, "transmission", 1)
        for signal in (reflected, transmitted):
            self.assertLess(signal[50, 50], 1)
            self.assertGreater(signal[50, 54], signal[50, 60])
            self.assertGreater(signal[50, 60], 0)
            self.assertEqual(signal[0, 0], 0)
            self.assertAlmostEqual(signal.sum(), mark.sum(), delta=1)
        self.assertGreater(transmitted[50, 60], reflected[50, 60])
        for value in (-1, 2.1, float("nan")):
            with self.assertRaises(ValueError):
                scan_light(mark, 6, "reflection", value)

    def test_zero_scan_strength_matches_unscanned_print_for_every_material(self):
        bands = swaths(self.im, self.tags, "DSC_5567.jpg")
        for material in MATERIALS:
            plain = frame(self.im, bands, material=material, scan="off")
            for scan in ("reflection", "transmission"):
                zero = frame(self.im, bands, material=material, scan=scan, strength=0)
                self.assertEqual(plain.tobytes(), zero.tobytes())

    def test_solid_brackets_are_separate_from_the_nine_inkjet_rows(self):
        for show in (True, False):
            pattern = swaths(self.im, self.tags, "DSC_5567.jpg", show)
            right = pattern.chart_right
            mask = np.asarray(bracket_mask(4810, 180, right))
            for col in (right - CHART_SPAN, right):
                self.assertFalse(pattern.bottom[:, col - 2 : col + 3].any())
                pixels = mask[:, col * 10 : col * 10 + 10]
                self.assertGreaterEqual((pixels[40:140] == 255).all(axis=0).sum(), 6)
            self.assertFalse(mask[:, (right - CHART_SPAN + 4) * 10 : (right - 3) * 10].any())

    def test_frame_preserves_photo_except_rounded_corners(self):
        bands = swaths(self.im, self.tags, "DSC_5567.jpg")
        original = np.asarray(self.im)
        for material, stock in MATERIALS.items():
            for scan in SCANS:
                with self.subTest(material=material, scan=scan):
                    out = frame(self.im, bands, material=material, scan=scan)
                    x = (out.width - self.im.width) // 2
                    y = (out.height - self.im.height) // 2
                    body = np.asarray(out)[y:-y, x:-x]
                    self.assertTrue(np.array_equal(body[12:-12], original[12:-12]))
                    self.assertTrue(np.array_equal(body[:, 12:-12], original[:, 12:-12]))
                    self.assertEqual(out.getpixel((x, y)), stock.base)

    def test_file_number_changes_only_right_side_of_bottom(self):
        a = swaths(self.im, self.tags, "DSC_5567.jpg", index=False)
        b = swaths(self.im, self.tags, "picture.png")
        c = swaths(self.im, self.tags, "DSC_5567.jpg")
        np.testing.assert_array_equal(a.top, b.top)
        np.testing.assert_array_equal(a.bottom, b.bottom)
        np.testing.assert_array_equal(a[0], c[0])
        np.testing.assert_array_equal(a[1][:, :300], c[1][:, :300])
        self.assertFalse(np.array_equal(a[1], c[1]))
        self.assertEqual(frame(self.im, a).tobytes(), frame(self.im, b).tobytes())
