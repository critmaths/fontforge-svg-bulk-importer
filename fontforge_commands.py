from pathlib import Path
from typing import List, Optional, Sequence


def build_fontforge_command(
    fontforge_executable: str,
    script_path: Path,
    output_dir: Path,
    formats: Sequence[str],
    character_sets: Sequence[str],
    input_dir: Optional[Path] = None,
    font_name: str = "MyFont",
    family_config: Optional[Path] = None,
    custom_chars: str = "",
    separate_lowercase: bool = False,
    auto_align: bool = True,
    scale_mode: str = "proportional",
) -> List[str]:
    if not formats:
        raise ValueError("Select at least one output format.")
    if not character_sets:
        raise ValueError("Select at least one character set.")
    if scale_mode not in {"proportional", "uniform"}:
        raise ValueError("Scale mode must be 'proportional' or 'uniform'.")

    command = [
        fontforge_executable,
        "-lang=py",
        "-script",
        str(script_path),
    ]
    if family_config is not None:
        command.extend(("--family-config", str(family_config)))
    else:
        if input_dir is None:
            raise ValueError("Choose an SVG folder or a font family manifest.")
        if not font_name.strip():
            raise ValueError("Enter a font name.")
        command.extend(("--input", str(input_dir), "--name", font_name.strip()))

    command.extend(("--output-dir", str(output_dir), "--formats", *formats))
    command.extend(("--sets", *character_sets))
    if custom_chars.strip():
        command.extend(("--custom", custom_chars.strip()))
    if separate_lowercase:
        command.append("--separate-lowercase")
    if not auto_align:
        command.append("--no-auto-align")
    else:
        command.extend(("--scale-mode", scale_mode))
    return command
