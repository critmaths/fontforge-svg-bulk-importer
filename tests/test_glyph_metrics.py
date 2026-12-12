import json
import tempfile
import unittest
from pathlib import Path

from glyph_metrics import (
    compute_reference_height,
    compute_space_width,
    compute_target_height,
    compute_vertical_offset,
    normalize_stem_for_fallback,
    parse_svg_dimensions,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
PRESETS_PATH = REPO_ROOT / "presets" / "character_sets.json"


def _write_svg(path: Path, width_attr: str = "", height_attr: str = "", viewbox: str = "") -> Path:
    attrs = []
    if width_attr:
        attrs.append(f'width="{width_attr}"')
    if height_attr:
        attrs.append(f'height="{height_attr}"')
    if viewbox:
        attrs.append(f'viewBox="{viewbox}"')
    attr_str = " ".join(attrs)
    path.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" {attr_str}><rect x="0" y="0" width="10" height="10"/></svg>',
        encoding="utf-8",
    )
    return path


class GlyphMetricsTests(unittest.TestCase):
    def test_parse_svg_dimensions_units_and_fallbacks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            mm_svg = _write_svg(root / "mm.svg", "7.020mm", "7.455mm", "0 0 7.02 7.455")
            dims = parse_svg_dimensions(mm_svg)
            self.assertIsNotNone(dims)
            self.assertAlmostEqual(dims[0], 7.020 * 96.0 / 25.4, places=3)
            self.assertAlmostEqual(dims[1], 7.455 * 96.0 / 25.4, places=3)

            px_svg = _write_svg(root / "px.svg", "100px", "200px")
            self.assertEqual(parse_svg_dimensions(px_svg), (100.0, 200.0))

            in_svg = _write_svg(root / "in.svg", "1in", "2in")
            self.assertEqual(parse_svg_dimensions(in_svg), (96.0, 192.0))

            pt_svg = _write_svg(root / "pt.svg", "72pt", "36pt")
            self.assertEqual(parse_svg_dimensions(pt_svg), (96.0, 48.0))

            vb_svg = _write_svg(root / "vb.svg", viewbox="0 0 42.5 85")
            self.assertEqual(parse_svg_dimensions(vb_svg), (42.5, 85.0))

            pct_vb_svg = _write_svg(root / "pct.svg", "100%", "100%", "0 0 50 60")
            self.assertEqual(parse_svg_dimensions(pct_vb_svg), (50.0, 60.0))

            bad_svg = root / "bad.svg"
            bad_svg.write_text("<not-valid-xml", encoding="utf-8")
            self.assertIsNone(parse_svg_dimensions(bad_svg))

            empty_svg = _write_svg(root / "empty.svg")
            self.assertIsNone(parse_svg_dimensions(empty_svg))

    def test_compute_reference_height_ignores_q_descender(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a_svg = _write_svg(root / "A.svg", "7.020mm", "7.455mm")
            b_svg = _write_svg(root / "B.svg", "5.842mm", "7.447mm")
            h_svg = _write_svg(root / "H.svg", "6.096mm", "7.457mm")
            q_svg = _write_svg(root / "Q.svg", "6.519mm", "8.558mm")
            dot_svg = _write_svg(root / "dot.svg", "1.524mm", "1.609mm")

            ref = compute_reference_height({"A": a_svg, "B": b_svg, "H": h_svg, "Q": q_svg, ".": dot_svg})
            expected_mm = 7.455 * 96.0 / 25.4
            self.assertAlmostEqual(ref, expected_mm, places=3)

    def test_compute_target_height_proportional_vs_uniform(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a_svg = _write_svg(root / "A.svg", "7.020mm", "7.455mm")
            q_svg = _write_svg(root / "Q.svg", "6.519mm", "8.558mm")
            dot_svg = _write_svg(root / "dot.svg", "1.524mm", "1.609mm")
            ref = compute_reference_height({"A": a_svg, "Q": q_svg, ".": dot_svg})

            dot_prop = compute_target_height(".", dot_svg, ref, 700, "proportional")
            q_prop = compute_target_height("Q", q_svg, ref, 700, "proportional")
            self.assertAlmostEqual(dot_prop, 151.08, delta=1.5)
            self.assertAlmostEqual(q_prop, 803.57, delta=1.5)

            dot_uniform = compute_target_height(".", dot_svg, ref, 700, "uniform")
            self.assertEqual(dot_uniform, 700.0)

    def test_compute_vertical_offset_typographic_alignment(self):
        self.assertEqual(compute_vertical_offset("A", 700, 700, 200, "proportional"), 0.0)
        self.assertEqual(compute_vertical_offset(".", 151, 700, 200, "proportional"), 0.0)
        self.assertEqual(compute_vertical_offset("'", 274, 700, 200, "proportional"), 426.0)
        self.assertEqual(compute_vertical_offset('"', 277, 700, 200, "proportional"), 423.0)

        dash_y = compute_vertical_offset("-", 127, 700, 200, "proportional")
        self.assertAlmostEqual(dash_y, 700 * 0.48 - 127 / 2.0, places=3)

        q_y = compute_vertical_offset("Q", 804, 700, 200, "proportional")
        self.assertLess(q_y, -50.0)

        comma_y = compute_vertical_offset(",", 278, 700, 200, "proportional")
        self.assertLess(comma_y, -50.0)

        semi_y = compute_vertical_offset(";", 580, 700, 200, "proportional")
        self.assertLess(semi_y, -50.0)

        paren_y = compute_vertical_offset("(", 827, 700, 200, "proportional")
        self.assertAlmostEqual(paren_y, (700 - 827) / 2.0, places=3)

        self.assertEqual(compute_vertical_offset("g", 650, 700, 200, "proportional", separate_lowercase=False), 0.0)
        self.assertLess(compute_vertical_offset("g", 650, 700, 200, "proportional", separate_lowercase=True), 0.0)

        self.assertEqual(compute_vertical_offset("'", 274, 700, 200, "uniform"), 0.0)

    def test_compute_space_width(self):
        self.assertEqual(compute_space_width([600, 620, 640], None, 1000), 260)
        self.assertEqual(compute_space_width([200], None, 1000), 220)
        self.assertEqual(compute_space_width([2000], None, 1000), 500)
        self.assertEqual(compute_space_width([600], 350, 1000), 350)
        self.assertEqual(compute_space_width([], None, 1000), 300)

    def test_preset_aliases_and_stem_fallback(self):
        presets = json.loads(PRESETS_PATH.read_text(encoding="utf-8"))
        aliases = presets["filename_aliases"]

        self.assertIn("periodcharacter", aliases["."])
        self.assertIn("amperstandcharacter", aliases["&"])
        self.assertIn("openparanthesischaracter", aliases["("])
        self.assertIn("dashcharacter", aliases["-"])
        self.assertIn("fslashcharacter", aliases["/"])

        self.assertEqual(normalize_stem_for_fallback("PERIODcharacter"), "period")
        self.assertEqual(normalize_stem_for_fallback("EXCLAMATIONMARKcharacter"), "exclamation")
        self.assertEqual(normalize_stem_for_fallback("DOLLARSIGNcharacter"), "dollar")


if __name__ == "__main__":
    unittest.main()
