# AltRaw Edgeprint

A digital photo border with a nine-row inkjet imprint. The camera name, ISO and exposure settings come from EXIF. The image supplies the histogram.

![Monument Valley at sunset with a camera imprint and exposure histogram](docs/valley.png)

[Monument Valley 2019](https://commons.wikimedia.org/wiki/File:Monument_Valley_2019.jpg) by PrinceVarkana, [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). Resized and framed with Edgeprint.

## Try it

Install Python 3.10 or newer and [ExifTool](https://exiftool.org/) on the system path. Run these commands in this directory. Use a new file name for each output.

```sh
python -m pip install -r requirements.txt
python frame.py photo.jpg framed.png
python frame.py edited.png proof.png --metadata original.NEF --ink bone --dots pattern
python frame.py original.NEF preview.png --preview JpgFromRaw --width 1600
```

- Input is an 8-bit RGB JPEG or PNG, at least 600 pixels wide after EXIF rotation. Embedded ICC profiles are converted to sRGB. Untagged input is treated as sRGB. Output is an sRGB PNG. The border extends the canvas and masks the four corners.
- Use `--metadata` to read the shooting data and file number from the original when an edited photo lacks EXIF. A camera model and positive ISO are required. Missing optional fields are omitted. The renderer supports uppercase Latin letters, numbers and common punctuation.
- `--preview JpgFromRaw` and `--preview PreviewImage` request a specific embedded JPEG from a RAW file. This demo does not develop RAW data.
- `--width` reduces the photo width before framing. Omit it for full size. Ink options are `amber`, `bone` and `ice`.
- The last four digits at the end of a source filename can help locate the original. Pass `--no-index` to hide them. The example uses this option because 2019 is a year. The exported file omits source EXIF. Text visible on the image remains visible when shared.

## Read the histogram

![Enlarged print showing paired columns of dots](docs/dots.png)

Each of the 32 bins covers eight consecutive sRGB luma codes, from black on the left to white on the right. Luma is computed from the rendered image before framing, using weights 0.2126, 0.7152 and 0.0722. This describes the displayed tones and cannot establish RAW sensor clipping.

The tallest bin occupies nine dots. Each nonempty bin gets at least one dot. The other heights follow the square root of the count relative to the peak. Each bin repeats its vertical pattern twice, with one blank column before the next bin. This keeps the columns apart after resampling.

The two solid brackets are preprinted. The histogram between them uses the same dot pitch and row positions as the exposure data.

`--dots pattern` writes three files to a new directory.

| File | Contents |
| --- | --- |
| `top.png`, `bottom.png` | 481 × 9 one-bit masks. White means one drop. Black means skip. |
| `brackets.png` | A separate antialiased coverage mask for the solid brackets at the output width and bottom band height. |

The rendered photo adds small variations in drop position, radius and ink spread. The brackets remain solid. These patterns have not been calibrated for a physical print head.

## Check the renderer

```sh
python -B -m unittest -v
```
