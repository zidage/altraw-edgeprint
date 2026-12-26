# AltRaw Edgeprint

A digital photo border with a nine-row print pattern. The camera name, ISO and exposure settings come from EXIF. The image supplies the histogram. The example uses white resin on matte black polyester with a reflective scan.

![Hong Kong harbour at dusk, with the camera settings and dot-matrix histogram printed on the border](docs/harbour.png)

*Hong Kong harbour · Panasonic DC-S5M2 · ISO 3200 · 28 mm · f/2.8 · 1/60 s*

## Try it

Install Python 3.10 or newer and [ExifTool](https://exiftool.org/) on the system path. Run these commands in this directory. Use a new file name for each output.

```sh
python -m pip install -r requirements.txt
python frame.py photo.jpg framed.png
python frame.py edited.png proof.png --metadata original.NEF --material metallic --dots pattern
python frame.py original.NEF preview.png --preview JpgFromRaw --width 1600 --material industrial
python frame.py photo.jpg backlit.png --material technical --scan transmission --scan-strength 0.8
```

- Input is an 8-bit RGB JPEG or PNG, at least 600 pixels wide after EXIF rotation. Embedded ICC profiles are converted to sRGB. Untagged input is treated as sRGB. Output is an sRGB PNG. The border extends the canvas and masks the four corners.
- Use `--metadata` to read the shooting data and file number from the original when an edited photo lacks EXIF. A camera model and positive ISO are required. Missing optional fields are omitted. The renderer supports uppercase Latin letters, numbers and common punctuation.
- `--preview JpgFromRaw` and `--preview PreviewImage` request a specific embedded JPEG from a RAW file. This demo does not develop RAW data.
- `--width` reduces the photo width before framing. Omit it for full size. An optional `--ink` override (`amber`, `bone` or `ice`) changes only the variable data colour.
- The file symbol and `5429` in the harbour example show the last four digits of the source filename. Pass `--no-index` to hide them. The exported file omits source EXIF. Text printed on the border remains visible when shared.

## Choose a material

![Harbour camera imprint in amber ink, white resin and silver ribbon, from top to bottom](docs/harbour-materials.png)

| `--material` in image order | Mark on matte black PET |
| --- | --- |
| `industrial` | Amber inkjet drops with slight variations in placement and size |
| `technical` (default) | Warm white resin, regular square cells with slightly rounded edges |
| `metallic` | Silver ribbon with fine directional variation in reflected light |

The two transfer styles use a virtual 300 dpi head. Each active cell covers 2 × 2 heater dots on a three-dot pitch. The nine rows span 26 heater dots, about 2.2 mm. The rendering adds a small amount of thermal spread. The [Brady B-8115 data sheet](https://tds.bradyid.com/TDSdocs/B-8115.pdf) lists white and silver ribbons for matte black polyester. Colours, surface texture and spread are artistic estimates.

The centre marks, ISO ticks and solid histogram brackets are preprinted. The scale runs from ISO 100 to 25600 in third stops. A short line at the nearest end replaces the pointer outside that range. The numerical ISO always comes from the file.

## Choose the lighting

![White resin letter detail, from top to bottom, with scanning off, reflected light and backlighting](docs/harbour-scan.png)

| `--scan` in image order | Lighting model |
| --- | --- |
| `off` | The original print texture, with optical spread disabled |
| `reflection` (default) | A front lamp illuminates the print. A little light spreads into the surrounding black. |
| `transmission` | A hypothetical clear carrier with a black mask and translucent windows shaped like the variable marks. The coloured windows admit backlight. Fixed marks still receive front light. |

The last option changes the imagined construction. Opaque black stock and silver ribbon would block the backlight. In this mode the material determines the window shape and tint. The silver surface streaks fade as the backlight takes over. See [Epson's description of the transparency light source](https://files.support.epson.com/pdf/per245/per245pg.pdf#page=3).

`--scan-strength` ranges from 0 to 2 and defaults to 1. Zero reproduces the unscanned print. A narrow blur and two weaker, wider blurs redistribute light in linear space. Their radii follow the printed dot pitch. Only the border is scanned. The simulation has no calibration to a specific scanner or printer.

## Read the histogram

![The harbour histogram with solid brackets in amber, white and silver, from top to bottom](docs/harbour-dots.png)

Each of the 32 bins covers eight consecutive sRGB luma codes, from black on the left to white on the right. Luma is computed from the rendered image before framing, using weights 0.2126, 0.7152 and 0.0722. This describes the displayed tones and cannot establish RAW sensor clipping.

The tallest bin occupies nine dots. Each nonempty bin gets at least one dot. The other heights follow the square root of the count relative to the peak. Each bin repeats its vertical pattern twice, with one blank column before the next bin. This keeps the columns apart after resampling.

The two solid brackets are preprinted. The histogram between them uses the same dot pitch and row positions as the exposure data.

`--dots pattern` writes the print layers to a new directory, before optical effects.

| File | Contents |
| --- | --- |
| `top.png`, `bottom.png` | 481 × 9 one-bit masks of the variable data. White means print. Black means skip. |
| `top-fixed.png`, `bottom-fixed.png` | Antialiased preprint masks at the output band size. |
| `top-transfer.png`, `bottom-transfer.png` | 1442 × 26 one-bit heater patterns for the two thermal transfer styles only. |
| `brackets.png` | A separate antialiased coverage mask for the solid brackets at the output width and bottom band height. |

## Check the renderer

```sh
python -B -m unittest -v
```
