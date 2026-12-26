"""Exercise the print pattern separately from its appearance on the photo."""

import unittest

import numpy as np
from PIL import Image

from frame import frame, settings, swaths
from mark import HEAD, BINS, ROWS, COLUMNS, CHART_SPAN, bracket_mask, chart, histogram, jet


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

    def test_single_ink_and_centre_marks(self):
        top, bottom, _ = swaths(self.im, self.tags, "DSC_5567.jpg")
        for grid in (top, bottom):
            self.assertEqual(grid.shape, (9, 481))
            self.assertEqual(Image.fromarray(grid).mode, "1")
        np.testing.assert_array_equal(top[:, 236:245], bottom[::-1, 236:245])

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
        out = frame(self.im, bands)
        x = (out.width - self.im.width) // 2
        y = (out.height - self.im.height) // 2
        body = np.asarray(out)[y:-y, x:-x]
        original = np.asarray(self.im)
        self.assertTrue(np.array_equal(body[12:-12], original[12:-12]))
        self.assertTrue(np.array_equal(body[:, 12:-12], original[:, 12:-12]))
        self.assertEqual(out.getpixel((x, y)), (12, 12, 13))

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
