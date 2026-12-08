import queue
import shutil
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import List, Optional, Sequence


SCRIPT_DIR = Path(__file__).resolve().parent
IMPORTER_SCRIPT = SCRIPT_DIR / "bulk_import.py"
FORMATS = ("ttf", "otf", "woff", "woff2", "sfd")
CHARACTER_SETS = (
    ("Letters", "letters", True),
    ("Numbers", "numbers", True),
    ("Core punctuation", "core-punctuation", True),
    ("Extra punctuation", "extra-punctuation", False),
    ("Symbols", "symbols", False),
    ("International", "international", False),
)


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
) -> List[str]:
    if not formats:
        raise ValueError("Select at least one output format.")
    if not character_sets:
        raise ValueError("Select at least one character set.")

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
    return command


def find_fontforge_command() -> str:
    return shutil.which("fontforge") or shutil.which("fontforge.exe") or ""


class FontForgeGUI:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("FontForge SVG Font Builder")
        self.root.minsize(720, 680)
        self.events = queue.Queue()
        self.worker = None

        self.fontforge_path = tk.StringVar(value=find_fontforge_command())
        self.input_dir = tk.StringVar()
        self.family_config = tk.StringVar()
        self.output_dir = tk.StringVar(value=str(SCRIPT_DIR / "dist"))
        self.font_name = tk.StringVar(value="MyFont")
        self.custom_chars = tk.StringVar()
        self.separate_lowercase = tk.BooleanVar(value=False)
        self.auto_align = tk.BooleanVar(value=True)
        self.formats = {
            name: tk.BooleanVar(value=name in {"ttf", "sfd"})
            for name in FORMATS
        }
        self.character_sets = {
            key: tk.BooleanVar(value=default)
            for _, key, default in CHARACTER_SETS
        }
        self.status = tk.StringVar(value="Choose your SVG folder to get started.")

        self._build_window()
        self.root.after(100, self._read_events)

    def _build_window(self) -> None:
        body = ttk.Frame(self.root, padding=16)
        body.grid(row=0, column=0, sticky="nsew")
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=1)

        ttk.Label(
            body,
            text="Build a font from your SVG glyphs",
            font=("", 16, "bold"),
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            body,
            text="Select your artwork, choose formats, and let FontForge build the font.",
        ).grid(row=1, column=0, sticky="w", pady=(4, 14))

        paths = ttk.LabelFrame(body, text="Project", padding=10)
        paths.grid(row=2, column=0, sticky="ew")
        paths.columnconfigure(1, weight=1)
        self._path_row(
            paths, 0, "FontForge program", self.fontforge_path, self._choose_fontforge,
        )
        self._path_row(
            paths, 1, "SVG glyph folder", self.input_dir, self._choose_input,
        )
        self._path_row(
            paths, 2, "Family manifest (optional)", self.family_config, self._choose_family,
        )
        self._path_row(
            paths, 3, "Output folder", self.output_dir, self._choose_output,
        )
        ttk.Label(paths, text="Font name").grid(row=4, column=0, sticky="w", pady=4)
        ttk.Entry(paths, textvariable=self.font_name).grid(
            row=4, column=1, columnspan=2, sticky="ew", pady=4,
        )
        ttk.Label(
            paths,
            text="Use a family manifest to build multiple styles in one run.",
            wraplength=660,
        ).grid(row=5, column=0, columnspan=3, sticky="w", pady=(4, 0))

        options = ttk.Frame(body)
        options.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        options.columnconfigure(0, weight=1)
        options.columnconfigure(1, weight=1)

        formats = ttk.LabelFrame(options, text="Export formats", padding=8)
        formats.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        for index, name in enumerate(FORMATS):
            ttk.Checkbutton(
                formats,
                text=name.upper(),
                variable=self.formats[name],
            ).grid(row=index // 3, column=index % 3, sticky="w", padx=4, pady=3)

        sets = ttk.LabelFrame(options, text="Character sets", padding=8)
        sets.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        for index, (label, key, _) in enumerate(CHARACTER_SETS):
            ttk.Checkbutton(
                sets,
                text=label,
                variable=self.character_sets[key],
            ).grid(row=index // 2, column=index % 2, sticky="w", padx=4, pady=3)

        details = ttk.Frame(body)
        details.grid(row=4, column=0, sticky="ew", pady=(10, 0))
        details.columnconfigure(1, weight=1)
        ttk.Label(details, text="Extra characters / U+ codes").grid(
            row=0, column=0, sticky="w", padx=(0, 10),
        )
        ttk.Entry(details, textvariable=self.custom_chars).grid(
            row=0, column=1, sticky="ew",
        )
        ttk.Checkbutton(
            details,
            text="Look for separate lowercase SVG files",
            variable=self.separate_lowercase,
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Checkbutton(
            details,
            text="Auto-scale glyph height and align side bearings",
            variable=self.auto_align,
        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(2, 0))

        actions = ttk.Frame(body)
        actions.grid(row=5, column=0, sticky="ew", pady=(12, 4))
        self.run_button = ttk.Button(actions, text="Build font", command=self._start_build)
        self.run_button.pack(side="left")
        ttk.Label(actions, textvariable=self.status).pack(side="left", padx=12)

        log_frame = ttk.LabelFrame(body, text="Build output", padding=6)
        log_frame.grid(row=6, column=0, sticky="nsew", pady=(4, 0))
        body.rowconfigure(6, weight=1)
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        self.log = tk.Text(log_frame, height=10, wrap="word", state="disabled")
        scrollbar = ttk.Scrollbar(log_frame, orient="vertical", command=self.log.yview)
        self.log.configure(yscrollcommand=scrollbar.set)
        self.log.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

    @staticmethod
    def _path_row(parent, row, label, variable, choose) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=4, padx=(0, 8))
        ttk.Entry(parent, textvariable=variable).grid(row=row, column=1, sticky="ew", pady=4)
        ttk.Button(parent, text="Browse...", command=choose).grid(
            row=row, column=2, sticky="e", pady=4, padx=(8, 0),
        )

    def _choose_fontforge(self) -> None:
        path = filedialog.askopenfilename(title="Select the FontForge program")
        if path:
            self.fontforge_path.set(path)

    def _choose_input(self) -> None:
        path = filedialog.askdirectory(title="Select the folder containing SVG glyphs")
        if path:
            self.input_dir.set(path)

    def _choose_family(self) -> None:
        path = filedialog.askopenfilename(
            title="Select a font-family JSON manifest",
            filetypes=(("JSON files", "*.json"), ("All files", "*")),
        )
        if path:
            self.family_config.set(path)

    def _choose_output(self) -> None:
        path = filedialog.askdirectory(title="Select an output folder")
        if path:
            self.output_dir.set(path)

    def _selected_formats(self) -> List[str]:
        return [name for name in FORMATS if self.formats[name].get()]

    def _selected_sets(self) -> List[str]:
        return [key for _, key, _ in CHARACTER_SETS if self.character_sets[key].get()]

    def _make_command(self) -> List[str]:
        candidate = self.fontforge_path.get().strip()
        executable = shutil.which(candidate) if candidate else None
        if executable is None and candidate and Path(candidate).is_file():
            executable = str(Path(candidate).resolve())
        if executable is None:
            raise ValueError(
                "FontForge was not found. Install it, put its command on PATH, "
                "or browse to the FontForge program."
            )

        manifest_text = self.family_config.get().strip()
        manifest = Path(manifest_text).expanduser() if manifest_text else None
        input_text = self.input_dir.get().strip()
        input_dir = Path(input_text).expanduser() if input_text else None
        output_dir = Path(self.output_dir.get()).expanduser()

        if manifest is not None:
            if not manifest.is_file():
                raise ValueError(f"Font-family manifest does not exist: {manifest}")
        else:
            if input_dir is None or not input_dir.is_dir():
                raise ValueError("Choose an existing folder containing SVG glyphs.")
            if not any(path.is_file() and path.suffix.lower() == ".svg" for path in input_dir.iterdir()):
                raise ValueError(f"No SVG files were found in: {input_dir}")

        return build_fontforge_command(
            fontforge_executable=executable,
            script_path=IMPORTER_SCRIPT,
            output_dir=output_dir,
            formats=self._selected_formats(),
            character_sets=self._selected_sets(),
            input_dir=input_dir,
            font_name=self.font_name.get(),
            family_config=manifest,
            custom_chars=self.custom_chars.get(),
            separate_lowercase=self.separate_lowercase.get(),
            auto_align=self.auto_align.get(),
        )

    def _start_build(self) -> None:
        if self.worker is not None and self.worker.is_alive():
            return
        try:
            command = self._make_command()
        except (OSError, ValueError) as error:
            messagebox.showerror("Cannot start build", str(error), parent=self.root)
            return

        self._append_log("Starting FontForge...\n")
        self.status.set("Building...")
        self.run_button.configure(state="disabled")
        self.worker = threading.Thread(target=self._run_command, args=(command,), daemon=True)
        self.worker.start()

    def _run_command(self, command: Sequence[str]) -> None:
        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if process.stdout is not None:
                for line in process.stdout:
                    self.events.put(("log", line))
            return_code = process.wait()
        except OSError as error:
            self.events.put(("error", f"Could not run FontForge: {error}"))
            return
        self.events.put(("finished", return_code))

    def _append_log(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text)
        self.log.see("end")
        self.log.configure(state="disabled")

    def _read_events(self) -> None:
        while True:
            try:
                event, value = self.events.get_nowait()
            except queue.Empty:
                break

            if event == "log":
                self._append_log(value)
            elif event == "error":
                self._append_log(value + "\n")
                self.status.set("Could not start FontForge.")
                self.run_button.configure(state="normal")
                messagebox.showerror("FontForge error", value, parent=self.root)
            elif event == "finished":
                self.run_button.configure(state="normal")
                if value == 0:
                    self.status.set("Build complete.")
                    self._append_log("Build complete.\n")
                else:
                    self.status.set(f"Build failed (exit code {value}).")
                    self._append_log(f"FontForge exited with code {value}.\n")

        self.root.after(100, self._read_events)


def main() -> None:
    root = tk.Tk()
    FontForgeGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
