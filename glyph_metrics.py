"""Pure-Python SVG dimension parsing, proportional scaling, and metric helpers."""

import re
import statistics
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, Optional, Sequence, Tuple

REFERENCE_CAP_CHARS = "ABCDEFGHIKLMNOPRSTUVWXYZ"

TOP_ALIGNED_CHARS = frozenset({"'", '"', "*", "“", "”", "‘", "’", "`", "^", "°", "™", "®"})
MID_ALIGNED_CHARS = frozenset({"-", "–", "—", "+", "=", "~", ":", "•"})
OVERSHOOT_CHARS = frozenset({"(", ")", "[", "]", "{", "}", "|", "$", "@", "/", "\\"})
LOWERCASE_DESCENDERS = frozenset({"g", "j", "p", "q", "y"})

UNIT_TO_PX = {
    "": 1.0,
    "px": 1.0,
    "mm": 96.0 / 25.4,
    "cm": 96.0 / 2.54,
    "in": 96.0,
    "pt": 96.0 / 72.0,
    "pc": 16.0,
}

_LENGTH_RE = re.compile(r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*([a-zA-Z%]*)\s*$")


def _parse_css_length(raw: Optional[str]) -> Optional[float]:
    if not raw:
        return None
    match = _LENGTH_RE.match(raw)
    if not match:
        return None
    value = float(match.group(1))
    unit = match.group(2).lower()
    if unit == "%" or unit not in UNIT_TO_PX:
        return None
    if value <= 0:
        return None
    return value * UNIT_TO_PX[unit]


def _parse_viewbox(raw: Optional[str]) -> Optional[Tuple[float, float]]:
    if not raw:
        return None
    parts = re.split(r"[\s,]+", raw.strip())
    if len(parts) != 4:
        return None
    try:
        width = float(parts[2])
        height = float(parts[3])
    except ValueError:
        return None
    if width <= 0 or height <= 0:
        return None
    return width, height


def parse_svg_dimensions(svg_path: Path) -> Optional[Tuple[float, float]]:
    """Parse physical (width, height) in 96-DPI px from an SVG file, falling back to viewBox."""
    try:
        tree = ET.parse(svg_path)
    except (ET.ParseError, OSError):
        return None

    root = tree.getroot()
    width = _parse_css_length(root.attrib.get("width"))
    height = _parse_css_length(root.attrib.get("height"))
    if width is not None and height is not None:
        return width, height

    return _parse_viewbox(root.attrib.get("viewBox"))


def compute_reference_height(char_to_svg: Dict[str, Path]) -> Optional[float]:
    """Return the median SVG height of standard uppercase cap-height glyphs."""
    cap_heights = []
    for ch in REFERENCE_CAP_CHARS:
        svg_path = char_to_svg.get(ch)
        if svg_path is None:
            continue
        dims = parse_svg_dimensions(svg_path)
        if dims is not None and dims[1] > 0:
            cap_heights.append(dims[1])

    if cap_heights:
        return statistics.median(cap_heights)

    fallback_heights = []
    for svg_path in char_to_svg.values():
        dims = parse_svg_dimensions(svg_path)
        if dims is not None and dims[1] > 0:
            fallback_heights.append(dims[1])

    if fallback_heights:
        return statistics.median(fallback_heights)
    return None


def compute_target_height(
    char: str,
    svg_path: Path,
    reference_height: Optional[float],
    cap_height: float,
    scale_mode: str,
) -> float:
    """Compute target font-unit height for a glyph in proportional or uniform mode."""
    if scale_mode == "proportional" and reference_height and reference_height > 0:
        dims = parse_svg_dimensions(svg_path)
        if dims is not None and dims[1] > 0:
            return float(cap_height) * (dims[1] / reference_height)
    return float(cap_height)


def compute_vertical_offset(
    char: str,
    glyph_height: float,
    cap_height: float,
    descent: float,
    scale_mode: str,
    separate_lowercase: bool = False,
) -> float:
    """Return target ymin in font units for typographically sensible baseline placement."""
    if scale_mode != "proportional":
        return 0.0

    if char in TOP_ALIGNED_CHARS:
        return float(cap_height) - float(glyph_height)

    if char in MID_ALIGNED_CHARS:
        return (float(cap_height) * 0.48) - (float(glyph_height) / 2.0)

    if char in OVERSHOOT_CHARS:
        if glyph_height > cap_height:
            return (float(cap_height) - float(glyph_height)) / 2.0
        return 0.0

    if char == "Q" or (char == "q" and not separate_lowercase):
        if glyph_height > cap_height * 1.05:
            return max(-float(descent) * 0.85, float(cap_height) - float(glyph_height))
        return 0.0

    if char == ",":
        return -min(float(glyph_height) * 0.40, float(descent) * 0.75)

    if char == ";":
        return -min(float(glyph_height) * 0.20, float(descent) * 0.75)

    if char == "_":
        return -min(float(glyph_height), float(descent) * 0.70)

    if separate_lowercase and char in LOWERCASE_DESCENDERS:
        return -min(float(glyph_height) * 0.25, float(descent) * 0.85)

    return 0.0


def compute_space_width(
    letter_widths: Sequence[float],
    explicit_space_width: Optional[int],
    em: int,
) -> int:
    """Compute a proportional space advance width unless explicitly overridden."""
    if explicit_space_width is not None and explicit_space_width > 0:
        return int(explicit_space_width)

    if letter_widths:
        raw = int(round(statistics.median(letter_widths) * 0.42))
        min_w = int(em * 0.22)
        max_w = int(em * 0.50)
        return max(min_w, min(max_w, raw))

    return int(round(em * 0.30))


def normalize_stem_for_fallback(stem: str) -> str:
    """Normalize descriptive SVG filename stems by stripping trailing suffixes."""
    normalized = stem.strip().lower()
    suffixes = ("character", "sign", "mark")
    changed = True
    while changed:
        changed = False
        for suffix in suffixes:
            if normalized.endswith(suffix) and len(normalized) > len(suffix):
                normalized = normalized[: -len(suffix)]
                changed = True
    return normalized
