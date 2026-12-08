# FontForge SVG Bulk Importer

Created by [The Intelligence Agency](https://theintelligenceagency.net/) for making reusable SVG-based fonts across Windows, macOS, and Linux.

A cross-platform command-line tool for converting folders of SVG glyph artwork into FontForge fonts and exporting common web and desktop font formats.

Start with your own SVG artwork; the optional Tia example below shows what a finished font can look like.

[![Latest release](https://img.shields.io/github/v/release/critmaths/fontforge-svg-bulk-importer?label=download)](https://github.com/critmaths/fontforge-svg-bulk-importer/releases/latest)

![Font workflow: SVG glyphs to family styles to font files](assets/font-workflow.svg)

## Download and setup

1. Download the [latest ready-to-use ZIP release](https://github.com/critmaths/fontforge-svg-bulk-importer/releases/latest) and extract it.
2. Install FontForge for your operating system using the links below.
3. Add your SVG glyph files to a folder, then run `bulk_import.py` with the Python environment that can import FontForge.

The ZIP includes the importer, presets, examples, and this guide. FontForge is a separate prerequisite and is not bundled.

## Supported platforms

- Windows
- macOS
- Linux

## Supported outputs

- TTF
- OTF
- WOFF
- WOFF2
- SFD

FontForge availability varies by platform and FontForge version. TTF, OTF, and SFD are the most broadly supported.

## Requirements

Install FontForge for your operating system:

- [Download FontForge for Windows, macOS, or Linux](https://fontforge.org/en-US/downloads/)
- Windows: use the [Windows download page](https://fontforge.org/en-US/downloads/windows/)
- macOS: use the [macOS download page](https://fontforge.org/en-US/downloads/mac/) or run `brew install --cask fontforge`
- Linux: use the [GNU+Linux download page](https://fontforge.org/en-US/downloads/gnulinux/) or a distribution package, for example `sudo apt install fontforge python3-fontforge`

FontForge must provide the `fontforge` Python module. Running `python -c "import fontforge"` should succeed.

## SVG naming

Place SVG files in one folder. The importer recognizes these names automatically:

- `A.svg` - uppercase character
- `a.svg` - lowercase character
- `a_lower.svg`, `lower_a.svg`, `lc_a.svg`, or `U+0061.svg` - alternate lowercase names
- `0.svg`, `1.svg`, and other decimal or Unicode-code names
- `dot.svg`, `comma.svg`, `slash.svg`, `dash.svg`, and similar aliases

The `presets/character_sets.json` file defines the character sets and filename aliases.

## Quick start

Copy `examples/sample.svg` into a folder and add your own SVGs beside it.

Interactive mode:

```text
python bulk_import.py
```

The script prompts for the SVG folder and export settings.

Command-line mode:

```text
python bulk_import.py --input ./my-svg-glyphs --name MyFont --output-dir ./dist --formats ttf otf sfd
```

Only import selected character sets:

```text
python bulk_import.py --input ./my-svg-glyphs --name MyFont --sets letters numbers core-punctuation
```

## Build a font family

Use a JSON manifest when one font family has several styles. This is the simplest way to keep Regular, Bold, Italic, Light, and other versions organized.

```text
python bulk_import.py --family-config ./examples/font-family.json --formats ttf otf sfd
```

Example manifest:

```json
{
  "name": "MyFont",
  "styles": [
    { "name": "Regular", "input": "./regular", "weight": 400 },
    { "name": "Bold", "input": "./bold", "weight": 700 },
    { "name": "Italic", "input": "./italic", "weight": 400, "italic": true, "italic_angle": -12 }
  ]
}
```

Relative style paths are resolved from the manifest's folder. Each style produces separate files under the output directory, with a shared family name. The `weight` values follow common OS/2 weights: 300 Light, 400 Regular, 700 Bold, and 900 Black.

Run `python bulk_import.py --help` for all options.

## SVG requirements

- Use one glyph per SVG file.
- Keep artwork flat and convert text or strokes to outlines where appropriate.
- Avoid embedded raster images.
- SVG dimensions do not need to match exactly; the optional normalization step scales glyph height.

## How I made the Tia typeface

This real project shows the process behind the example font: start with artwork, trace the characters into individual SVG files, then assemble and export the font.

### 1. Start with the finished typeface artwork

This finished typeface artwork was the starting point for the process.

![The finished Tia typeface artwork used as the starting point](assets/tia-starting-typeface.jpeg)

### 2. Trace the characters in Inkscape

I brought the artwork into Inkscape and worked from it to create the vector characters.

![Tia characters being prepared in Inkscape](assets/tia-inkscape-work.png)

### 3. Save each glyph as its own SVG

Each letter, number, and supported symbol was saved as an individual SVG file in a folder.

![Folder containing the individual Tia SVG glyphs](assets/tia-svg-glyph-folder.png)

### 4. Build and preview the font

The SVG glyphs were assembled into a font and checked in the Windows font preview.

![Generated Tia font shown in the Windows font preview](assets/tia-font-preview.png)

The [`examples/tia-font/`](examples/tia-font/) folder includes sample TTF, SFD, and SVG files. Tia is available at [The Intelligence Agency](https://theintelligenceagency.net/).

## Project and font links

Every generated font can include its own project, copyright, license, and website metadata:

```text
python bulk_import.py --input ./my-svg-glyphs --name MyFont --website https://example.com/my-font --license-url https://example.com/license
```

## License

GPL-3.0. See [LICENSE](LICENSE).

