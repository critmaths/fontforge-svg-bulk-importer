import unittest
from pathlib import Path

from fontforge_commands import build_fontforge_command


class BuildFontForgeCommandTests(unittest.TestCase):
    def test_single_font_command_keeps_paths_as_separate_arguments(self):
        command = build_fontforge_command(
            fontforge_executable="fontforge",
            script_path=Path("bulk_import.py"),
            input_dir=Path("my svg glyphs"),
            output_dir=Path("font output"),
            font_name="My Display Font",
            formats=("ttf", "sfd"),
            character_sets=("letters", "numbers"),
            custom_chars="Ω",
            separate_lowercase=True,
            auto_align=False,
        )

        self.assertEqual(command[:4], ["fontforge", "-lang=py", "-script", "bulk_import.py"])
        input_index = command.index("--input")
        self.assertEqual(command[input_index:input_index + 4], [
            "--input",
            "my svg glyphs",
            "--name",
            "My Display Font",
        ])
        self.assertIn("--custom", command)
        self.assertIn("Ω", command)
        self.assertIn("--separate-lowercase", command)
        self.assertIn("--no-auto-align", command)
        self.assertNotIn("--scale-mode", command)

    def test_auto_align_includes_scale_mode_and_rejects_invalid(self):
        command = build_fontforge_command(
            fontforge_executable="fontforge",
            script_path=Path("bulk_import.py"),
            output_dir=Path("dist"),
            formats=("ttf",),
            character_sets=("letters",),
            input_dir=Path("glyphs"),
            auto_align=True,
            scale_mode="uniform",
        )
        mode_index = command.index("--scale-mode")
        self.assertEqual(command[mode_index:mode_index + 2], ["--scale-mode", "uniform"])

        with self.assertRaisesRegex(ValueError, "Scale mode"):
            build_fontforge_command(
                fontforge_executable="fontforge",
                script_path=Path("bulk_import.py"),
                output_dir=Path("dist"),
                formats=("ttf",),
                character_sets=("letters",),
                input_dir=Path("glyphs"),
                scale_mode="bogus",
            )

    def test_family_manifest_replaces_single_font_input(self):
        command = build_fontforge_command(
            fontforge_executable="fontforge",
            script_path=Path("bulk_import.py"),
            output_dir=Path("dist"),
            formats=("ttf",),
            character_sets=("letters",),
            family_config=Path("family.json"),
        )

        self.assertIn("--family-config", command)
        self.assertIn("family.json", command)
        self.assertNotIn("--input", command)
        self.assertNotIn("--name", command)

    def test_empty_formats_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "at least one output format"):
            build_fontforge_command(
                fontforge_executable="fontforge",
                script_path=Path("bulk_import.py"),
                output_dir=Path("dist"),
                formats=(),
                character_sets=("letters",),
                input_dir=Path("glyphs"),
            )


if __name__ == "__main__":
    unittest.main()
