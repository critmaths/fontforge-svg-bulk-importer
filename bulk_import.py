import argparse
import json
import math
import sys
from pathlib import Path

try:
    import fontforge
except ImportError:
    print("Error: the FontForge Python module is unavailable.")
    print("Install FontForge for your operating system, then run this script with its Python environment.")
    sys.exit(1)

from glyph_metrics import (
    compute_reference_height,
    compute_space_width,
    compute_target_height,
    compute_vertical_offset,
    normalize_stem_for_fallback,
)


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_PRESETS = SCRIPT_DIR / "presets" / "character_sets.json"
SUPPORTED_FORMATS = ("ttf", "otf", "woff", "woff2", "sfd")
PROJECT_URL = "https://github.com/critmaths/fontforge-svg-bulk-importer"
WEBSITE_URL = "https://theintelligenceagency.net/"


def prompt(label, default=None):
    suffix = f" [{default}]" if default else ""
    value = input(f"{label}{suffix}: ").strip()
    return value or default


def prompt_bool(label, default=True):
    hint = "Y/n" if default else "y/N"
    while True:
        answer = input(f"{label} ({hint}): ").strip().lower()
        if not answer:
            return default
        if answer in {"y", "yes", "true", "1"}:
            return True
        if answer in {"n", "no", "false", "0"}:
            return False
        print("Please enter y or n.")


def prompt_int(label, default):
    while True:
        try:
            return int(prompt(label, str(default)))
        except ValueError:
            print("Please enter a valid whole number.")


def load_presets(path):
    with path.open("r", encoding="utf-8") as preset_file:
        return json.load(preset_file)


def build_svg_lookup(input_dir):
    exact = {}
    fallback = {}
    for svg_path in sorted(input_dir.iterdir()):
        if svg_path.is_file() and svg_path.suffix.lower() == ".svg":
            stem_lower = svg_path.stem.lower()
            exact[stem_lower] = svg_path
            norm = normalize_stem_for_fallback(stem_lower)
            if norm and norm not in fallback:
                fallback[norm] = svg_path
    return {"exact": exact, "fallback": fallback}


def candidate_names(char, aliases, lowercase_mode):
    codepoint = ord(char)
    names = []

    if lowercase_mode:
        names.extend([
            f"{char}_lower",
            f"lower_{char}",
            f"lc_{char}",
            f"u+{codepoint:04x}",
            str(codepoint),
        ])
    else:
        names.append(char)
        if char.isalpha():
            names.extend((char.upper(), char.lower()))
        names.extend((f"u+{codepoint:04x}", str(codepoint)))

    names.extend(aliases.get(char, []))

    unique_names = []
    seen = set()
    for name in names:
        normalized = str(name).lower()
        if normalized not in seen:
            seen.add(normalized)
            unique_names.append(str(name))
    return unique_names


def find_svg(char, svg_lookup, aliases, lowercase_mode):
    if "exact" in svg_lookup and "fallback" in svg_lookup:
        exact_map = svg_lookup["exact"]
        fallback_map = svg_lookup["fallback"]
    else:
        exact_map = svg_lookup
        fallback_map = {}

    candidates = candidate_names(char, aliases, lowercase_mode)
    for name in candidates:
        key = name.lower()
        if key in exact_map:
            return exact_map[key]

    for name in candidates:
        norm = normalize_stem_for_fallback(name)
        if norm in fallback_map:
            return fallback_map[norm]

    return None


def clean_glyph_outlines(glyph):
    """Merge overlapping paths, fix contour winding direction, and snap coordinates."""
    glyph.removeOverlap()
    glyph.correctDirection()
    glyph.round()


def normalize_glyph(
    glyph,
    char,
    svg_path,
    reference_height,
    target_height,
    side_bearing,
    descent,
    scale_mode="proportional",
    separate_lowercase=False,
):
    desired_height = compute_target_height(
        char=char,
        svg_path=svg_path,
        reference_height=reference_height,
        cap_height=target_height,
        scale_mode=scale_mode,
    )

    xmin, ymin, xmax, ymax = glyph.boundingBox()
    height = ymax - ymin
    if height > 0 and desired_height > 0:
        scale = desired_height / height
        glyph.transform([scale, 0, 0, scale, 0, 0])

    xmin, ymin, xmax, ymax = glyph.boundingBox()
    scaled_height = ymax - ymin
    target_ymin = compute_vertical_offset(
        char=char,
        glyph_height=scaled_height,
        cap_height=target_height,
        descent=descent,
        scale_mode=scale_mode,
        separate_lowercase=separate_lowercase,
    )

    dx = (side_bearing - xmin) if xmax > xmin else 0.0
    dy = target_ymin - ymin
    if dx != 0.0 or dy != 0.0:
        glyph.transform([1, 0, 0, 1, dx, dy])

    glyph.correctDirection()
    glyph.round()

    xmin, _, xmax, _ = glyph.boundingBox()
    if xmax > xmin:
        if xmin != side_bearing:
            glyph.transform([1, 0, 0, 1, side_bearing - xmin, 0])
            glyph.round()
            _, _, xmax, _ = glyph.boundingBox()
        glyph.width = int(round(xmax + side_bearing))


def sync_vertical_metrics(font, default_ascent, default_descent):
    """Align OS/2, hhea, and Win ascent/descent tables to contain every glyph cleanly."""
    global_ymin = None
    global_ymax = None

    for glyph in font.glyphs():
        if not glyph.foreground or len(glyph.foreground) == 0:
            continue
        _, ymin, _, ymax = glyph.boundingBox()
        if global_ymin is None or ymin < global_ymin:
            global_ymin = ymin
        if global_ymax is None or ymax > global_ymax:
            global_ymax = ymax

    if global_ymax is not None:
        safe_ascent = max(int(default_ascent), int(math.ceil(global_ymax + 20)))
    else:
        safe_ascent = int(default_ascent)

    if global_ymin is not None:
        safe_descent = max(int(default_descent), int(math.ceil(max(0.0, -global_ymin) + 20)))
    else:
        safe_descent = int(default_descent)

    font.os2_typoascent_add = False
    font.os2_typodescent_add = False
    font.hhea_ascent_add = False
    font.hhea_descent_add = False
    font.os2_winascent_add = False
    font.os2_windescent_add = False

    if hasattr(font, "os2_use_typo_metrics"):
        font.os2_use_typo_metrics = True
    font.os2_typoascent = safe_ascent
    font.os2_typodescent = -safe_descent
    font.os2_typolinegap = 90
    font.hhea_ascent = safe_ascent
    font.hhea_descent = -safe_descent
    font.hhea_linegap = 90
    font.os2_winascent = safe_ascent
    font.os2_windescent = safe_descent


def parse_custom_chars(raw_input):
    characters = []
    for token in raw_input.split():
        upper_token = token.upper()
        if upper_token.startswith("U+") and len(upper_token) > 2:
            try:
                characters.append(chr(int(upper_token[2:], 16)))
                continue
            except ValueError:
                pass
        if token.lower().startswith("0x") and len(token) > 2:
            try:
                characters.append(chr(int(token[2:], 16)))
                continue
            except ValueError:
                pass
        characters.extend(ch for ch in token if not ch.isspace())
    return characters


def selected_characters(presets, selected_sets, custom_chars):
    characters = []
    set_names = {
        "letters": ("uppercase", "lowercase"),
        "numbers": ("numbers",),
        "core-punctuation": ("core_punctuation",),
        "extra-punctuation": ("extra_punctuation",),
        "symbols": ("symbols_legal",),
        "international": ("international_accents",),
    }

    for set_name in selected_sets:
        for preset_name in set_names[set_name]:
            characters.extend(presets.get(preset_name, ""))
    characters.extend(custom_chars)

    unique = []
    seen = set()
    for char in characters:
        codepoint = ord(char)
        if codepoint not in seen:
            seen.add(codepoint)
            unique.append(char)
    return unique


def load_family_config(path):
    path = path.resolve()
    with path.open("r", encoding="utf-8") as config_file:
        config = json.load(config_file)

    if not isinstance(config.get("styles"), list) or not config["styles"]:
        raise ValueError("Font family config must contain a non-empty 'styles' list.")

    config_dir = path.parent
    styles = []
    for style in config["styles"]:
        if not isinstance(style, dict) or not style.get("name") or not style.get("input"):
            raise ValueError("Each style requires 'name' and 'input' fields.")
        normalized = dict(style)
        normalized["family"] = config.get("name", "MyFont")
        normalized["input"] = str((config_dir / style["input"]).resolve())
        styles.append(normalized)
    return config, styles


def build_font(args, presets, style=None):
    style = style or {}
    input_dir = Path(style.get("input", args.input)).resolve()
    if not input_dir.is_dir():
        raise ValueError(f"Input folder does not exist: {input_dir}")

    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    family_name = style.get("family", args.name)
    style_name = style.get("name", "Regular")
    if style_name.lower() == "regular":
        display_name = family_name
        filename_name = family_name
    else:
        display_name = f"{family_name} {style_name}"
        filename_name = display_name.replace(" ", "")

    custom_chars = parse_custom_chars(args.custom or "")
    characters = selected_characters(presets, args.sets, custom_chars)
    svg_lookup = build_svg_lookup(input_dir)

    font = fontforge.font()
    font.fontname = filename_name
    font.familyname = family_name
    font.fullname = display_name
    font.weight = style_name
    font.italicangle = float(style.get("italic_angle", -12 if style.get("italic", False) else 0))
    font.os2_weight = int(style.get("weight", 400))
    if hasattr(font, "os2_stylemap"):
        if style.get("italic", False):
            font.os2_stylemap = 33 if style_name.lower() == "bold italic" else 1
        elif int(style.get("weight", 400)) >= 600:
            font.os2_stylemap = 32
        else:
            font.os2_stylemap = 64
    font.em = args.em
    font.ascent = args.ascent
    font.descent = args.descent
    if args.copyright:
        font.copyright = args.copyright
    if args.version:
        font.version = args.version
    metadata_lines = []
    if args.website:
        metadata_lines.append(f"Website: {args.website}")
    if args.license_url:
        metadata_lines.append(f"License: {args.license_url}")
    if args.comment:
        metadata_lines.append(args.comment)
    if metadata_lines:
        font.comment = "\n".join(metadata_lines)

    separate_lowercase = args.separate_lowercase
    aliases = presets.get("filename_aliases", {})
    char_to_svg = {}
    missing = []
    for char in characters:
        lowercase_mode = char.islower() and separate_lowercase
        svg_path = find_svg(char, svg_lookup, aliases, lowercase_mode)
        if svg_path is None:
            missing.append(f"{char} (U+{ord(char):04X})")
        else:
            char_to_svg[char] = svg_path

    scale_mode = style.get("scale_mode", getattr(args, "scale_mode", "proportional"))
    reference_height = compute_reference_height(char_to_svg)
    target_height = int(style.get("target_height", args.target_height))
    side_bearing = int(style.get("side_bearing", args.side_bearing))
    no_cleanup = bool(getattr(args, "no_cleanup", False))

    imported = []
    letter_widths = []

    for char in characters:
        svg_path = char_to_svg.get(char)
        if svg_path is None:
            continue

        glyph = font.createChar(ord(char))
        glyph.clear()
        glyph.importOutlines(str(svg_path))

        if not no_cleanup:
            clean_glyph_outlines(glyph)

        if args.auto_align:
            normalize_glyph(
                glyph=glyph,
                char=char,
                svg_path=svg_path,
                reference_height=reference_height,
                target_height=target_height,
                side_bearing=side_bearing,
                descent=args.descent,
                scale_mode=scale_mode,
                separate_lowercase=separate_lowercase,
            )
        else:
            xmin, _, xmax, _ = glyph.boundingBox()
            if xmax > xmin and xmax > glyph.width:
                glyph.width = int(round(xmax + side_bearing))

        if char.isupper() and char.isalpha():
            letter_widths.append(float(glyph.width))
        imported.append(char)

    space = font.createChar(ord(" "))
    space.width = compute_space_width(letter_widths, getattr(args, "space_width", None), args.em)

    sync_vertical_metrics(font, args.ascent, args.descent)

    sfd_path = output_dir / f"{filename_name}.sfd"
    font.save(str(sfd_path))
    print(f"Saved SFD: {sfd_path}")

    for format_name in args.formats:
        if format_name == "sfd":
            continue
        output_path = output_dir / f"{filename_name}.{format_name}"
        font.generate(str(output_path))
        print(f"Saved {format_name.upper()}: {output_path}")

    print(f"Imported {len(imported)} glyphs.")
    if missing:
        print(f"Skipped {len(missing)} characters with no matching SVG:")
        print("  " + ", ".join(missing))


def run_interactive(args, presets):
    if getattr(args, "family_config", None):
        _, styles = load_family_config(args.family_config)
        for style in styles:
            build_font(args, presets, style)
        return

    args.input = Path(prompt("Path to folder containing SVG files"))
    args.output_dir = Path(prompt("Output directory", "./dist"))
    args.name = prompt("Font name", "MyFont")
    args.separate_lowercase = not prompt_bool(
        "Use capital letter SVGs for both uppercase and lowercase?",
        True,
    )

    print("\nSelect character sets:")
    selected_sets = []
    choices = (
        ("letters", "Alphabet letters (A-Z / a-z)", True),
        ("numbers", "Numbers (0-9)", True),
        ("core-punctuation", "Core punctuation", True),
        ("extra-punctuation", "Extra punctuation and brackets", False),
        ("symbols", "Symbols and currency", False),
        ("international", "Accented and international characters", False),
    )
    for set_name, label, default in choices:
        if prompt_bool(f"  {label}", default):
            selected_sets.append(set_name)
    args.sets = selected_sets

    args.custom = prompt("Custom characters or U+XXXX code points (optional)", "")
    args.auto_align = prompt_bool("Auto-scale height and align side-bearings?", True)
    if args.auto_align:
        scale_choice = prompt("Scale mode (proportional or uniform)", "proportional").strip().lower()
        args.scale_mode = scale_choice if scale_choice in {"proportional", "uniform"} else "proportional"
        args.target_height = prompt_int("Target cap height in font units", 700)
        args.side_bearing = prompt_int("Side bearing in font units", 60)

    args.formats = [item.strip().lower() for item in prompt(
        "Formats (ttf, otf, woff, woff2, sfd)",
        "ttf sfd",
    ).replace(",", " ").split()]

    build_font(args, presets)


def main():
    parser = argparse.ArgumentParser(
        description="Import SVG glyph artwork into a FontForge font and export common formats.",
        epilog=f"Project: {PROJECT_URL}\nThe Intelligence Agency: {WEBSITE_URL}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--input", type=Path, help="Folder containing SVG glyph files")
    parser.add_argument("--output-dir", type=Path, default=Path("./dist"), help="Export folder")
    parser.add_argument("--name", default="MyFont", help="Font family and file name")
    parser.add_argument("--formats", nargs="+", choices=SUPPORTED_FORMATS, default=["ttf", "sfd"])
    parser.add_argument(
        "--sets",
        nargs="+",
        choices=["letters", "numbers", "core-punctuation", "extra-punctuation", "symbols", "international"],
        default=["letters", "numbers", "core-punctuation"],
    )
    parser.add_argument("--custom", default="", help="Additional characters or U+XXXX code points")
    parser.add_argument("--separate-lowercase", action="store_true", help="Look for separate lowercase SVG files")
    parser.add_argument("--no-auto-align", action="store_true", help="Disable glyph scaling and alignment")
    parser.add_argument(
        "--scale-mode",
        choices=["proportional", "uniform"],
        default="proportional",
        help="Scale glyphs proportionally relative to cap height or uniformly to target height",
    )
    parser.add_argument(
        "--no-cleanup",
        action="store_true",
        help="Skip automatic overlap removal and contour direction cleanup",
    )
    parser.add_argument("--target-height", type=int, default=700)
    parser.add_argument("--side-bearing", type=int, default=60)
    parser.add_argument("--em", type=int, default=1000)
    parser.add_argument("--ascent", type=int, default=800)
    parser.add_argument("--descent", type=int, default=200)
    parser.add_argument("--space-width", type=int, default=None)
    parser.add_argument("--copyright", default="", help="Copyright metadata for the generated font")
    parser.add_argument("--version", default="", help="Font version metadata")
    parser.add_argument("--website", default="", help="Website link stored in font metadata")
    parser.add_argument("--license-url", default="", help="License link stored in font metadata")
    parser.add_argument("--comment", default="", help="Additional comment stored in font metadata")
    parser.add_argument("--presets", type=Path, default=DEFAULT_PRESETS)
    parser.add_argument(
        "--family-config",
        type=Path,
        help="Build multiple styles from a JSON font-family manifest",
    )
    args = parser.parse_args()
    args.auto_align = not args.no_auto_align

    presets = load_presets(args.presets)
    if args.family_config:
        config, styles = load_family_config(args.family_config)
        args.name = config.get("name", args.name)
        if args.output_dir == Path("./dist"):
            args.output_dir = args.output_dir / args.name.replace(" ", "-").lower()
        for style in styles:
            build_font(args, presets, style)
    elif args.input is None:
        run_interactive(args, presets)
    else:
        build_font(args, presets)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"Error: {error}")
        sys.exit(1)
