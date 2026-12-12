import argparse
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

HAS_FONTFORGE = importlib.util.find_spec("fontforge") is not None

if HAS_FONTFORGE:
    import fontforge
    import bulk_import

REPO_ROOT = Path(__file__).resolve().parent.parent
PRESETS_PATH = REPO_ROOT / "presets" / "character_sets.json"


def _write_rect_svg(path: Path, width_mm: float, height_mm: float, overlap: bool = False) -> None:
    shapes = '<rect x="0.1" y="0.1" width="{w:.4f}" height="{h:.4f}"/>'.format(
        w=max(0.2, width_mm - 0.2),
        h=max(0.2, height_mm - 0.2),
    )
    if overlap:
        shapes = (
            f'<rect x="0.1" y="0.1" width="{width_mm * 0.65:.4f}" height="{height_mm - 0.2:.4f}"/>'
            f'<rect x="{width_mm * 0.30:.4f}" y="0.1" width="{width_mm * 0.65:.4f}" height="{height_mm - 0.2:.4f}"/>'
        )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width_mm}mm" height="{height_mm}mm" '
        f'viewBox="0 0 {width_mm} {height_mm}">{shapes}</svg>'
    )
    path.write_text(svg, encoding="utf-8")


@unittest.skipUnless(HAS_FONTFORGE, "fontforge module not available")
class FontBuildIntegrationTests(unittest.TestCase):
    def test_proportional_build_cleans_outlines_and_syncs_metrics(self):
        presets = json.loads(PRESETS_PATH.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            svg_dir = root / "svgs"
            out_dir = root / "dist"
            svg_dir.mkdir()

            _write_rect_svg(svg_dir / "A.svg", 7.020, 7.455)
            _write_rect_svg(svg_dir / "B.svg", 5.842, 7.447, overlap=True)
            _write_rect_svg(svg_dir / "Q.svg", 6.519, 8.558)
            _write_rect_svg(svg_dir / "PERIODcharacter.svg", 1.524, 1.609)
            _write_rect_svg(svg_dir / "DASHcharacter.svg", 3.387, 1.355)
            _write_rect_svg(svg_dir / "APOSTROPHEcharacter.svg", 1.570, 2.914)
            _write_rect_svg(svg_dir / "COMMAcharacter.svg", 1.524, 2.963)
            _write_rect_svg(svg_dir / "OPENPARANTHESIScharacter.svg", 2.709, 8.805)

            args = argparse.Namespace(
                input=svg_dir,
                output_dir=out_dir,
                name="TestPropFont",
                formats=["ttf", "sfd"],
                sets=["letters", "core-punctuation"],
                custom="",
                separate_lowercase=False,
                auto_align=True,
                scale_mode="proportional",
                no_cleanup=False,
                target_height=700,
                side_bearing=60,
                em=1000,
                ascent=800,
                descent=200,
                space_width=None,
                copyright="",
                version="",
                website="",
                license_url="",
                comment="",
            )

            bulk_import.build_font(args, presets)

            ttf_path = out_dir / "TestPropFont.ttf"
            self.assertTrue(ttf_path.is_file())

            font = fontforge.open(str(ttf_path))
            self.assertEqual(font.em, 1000)
            self.assertEqual(font.hhea_ascent, font.os2_typoascent)
            self.assertEqual(font.hhea_ascent, font.os2_winascent)
            self.assertEqual(font.hhea_descent, font.os2_typodescent)
            self.assertEqual(font.hhea_descent, -font.os2_windescent)

            for glyph in font.glyphs():
                if glyph.unicode >= 32 and glyph.unicode != ord(" "):
                    xmin, ymin, xmax, ymax = glyph.boundingBox()
                    self.assertGreaterEqual(ymin, font.hhea_descent)
                    self.assertLessEqual(ymax, font.hhea_ascent)
                    self.assertGreaterEqual(glyph.left_side_bearing, 45)
                    self.assertGreaterEqual(glyph.right_side_bearing, 45)

            g_a = font[ord("A")]
            bb_a = g_a.boundingBox()
            self.assertTrue(690 <= (bb_a[3] - bb_a[1]) <= 710)

            g_dot = font[ord(".")]
            bb_dot = g_dot.boundingBox()
            self.assertTrue(135 <= (bb_dot[3] - bb_dot[1]) <= 170)

            g_dash = font[ord("-")]
            bb_dash = g_dash.boundingBox()
            self.assertGreater(bb_dash[1], 200)
            self.assertLess(bb_dash[3], 500)

            g_apos = font[ord("'")]
            bb_apos = g_apos.boundingBox()
            self.assertGreaterEqual(bb_apos[3], 680)

            g_q = font[ord("Q")]
            bb_q = g_q.boundingBox()
            self.assertGreaterEqual(bb_q[3], 680)
            self.assertLess(bb_q[1], -30)

            g_b = font[ord("B")]
            self.assertGreater(len(g_b.foreground), 0)
            bb_b = g_b.boundingBox()
            self.assertGreater(bb_b[2] - bb_b[0], 0)

            g_space = font[ord(" ")]
            self.assertTrue(220 <= g_space.width <= 500)


if __name__ == "__main__":
    unittest.main()
