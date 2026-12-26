# /// script
# requires-python = ">=3.11"
# ///
"""Format all the code in this repository, or only check it.

    uv run .smia/format.py
    uv run .smia/format.py --check

The rules are the files that smia put beside the code. Code that others made
is left alone: everything outside the parts, and the folders in SKIPPED.
"""

import json
import subprocess
import sys
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parent.parent
# Exact versions, because a new version can format the same code differently.
RUFF = "ruff@0.17.8"
CLANG_FORMAT = "clang-format@23.1.8"
C_ENDINGS = {".c", ".h", ".cpp", ".hpp", ".ino"}
SKIPPED = {"build", ".pio", ".venv", "vendor", "third_party"}
FILES_PER_RUN = 100  # Windows limits the length of a command.


def code_folders(rules: str) -> list[Path]:
    """Find the folders where smia put this rules file."""
    record = json.loads((REPOSITORY / ".smia/installed.json").read_text(encoding="utf-8"))
    paths = [REPOSITORY / name for name in record if Path(name).name == rules]
    return [path.parent for path in paths if path.exists()]


def written_by_smia(folder: Path) -> list[str]:
    """Return the Python files in a folder that smia wrote, which are left as they are."""
    record = json.loads((REPOSITORY / ".smia/installed.json").read_text(encoding="utf-8"))
    start = folder.relative_to(REPOSITORY).as_posix()
    return [name for name in record if name.startswith(f"{start}/") and name.endswith(".py")]


def run(tool: str, *arguments: object) -> bool:
    """Run a formatting tool and tell whether it was satisfied."""
    command = ["uvx", "--quiet", *(str(part) for part in (tool, *arguments))]
    return subprocess.run(command, cwd=REPOSITORY, check=False).returncode == 0


def format_python(folder: Path, check: bool) -> bool:
    """Sort the imports and format the code."""
    skipped = [f"--exclude={name}" for name in (*sorted(SKIPPED), *written_by_smia(folder))]
    imports = run(
        RUFF, "check", "--quiet", "--select=I", *skipped, *([] if check else ["--fix"]), folder
    )
    layout = run(RUFF, "format", "--quiet", *skipped, *(["--check"] if check else []), folder)
    return imports and layout


def format_c(folder: Path, check: bool) -> bool:
    """Format every C and C++ file in a folder."""
    files = [
        path
        for path in sorted(folder.rglob("*"))
        if path.suffix in C_ENDINGS and not SKIPPED & set(path.relative_to(folder).parts)
    ]
    mode = ["--dry-run", "--Werror"] if check else ["-i"]
    results = [
        run(CLANG_FORMAT, "--style=file", *mode, *files[start : start + FILES_PER_RUN])
        for start in range(0, len(files), FILES_PER_RUN)
    ]
    return all(results)


def main() -> None:
    """Format or check every part."""
    if sys.argv[1:] not in ([], ["--check"]):
        sys.exit(__doc__)
    check = sys.argv[1:] == ["--check"]
    work = [(format_python, folder) for folder in code_folders("ruff.toml")]
    work += [(format_c, folder) for folder in code_folders(".clang-format")]
    if not work:
        print("There is no code to format yet.")
        return
    passed = True
    for formatter, folder in work:
        result = formatter(folder, check)
        name = folder.relative_to(REPOSITORY).as_posix()
        good, bad = ("formatted", "not formatted") if check else ("done", "failed")
        print(f"{name}: {good if result else bad}", flush=True)
        passed = passed and result
    if not passed:
        sys.exit("Run it without --check to format the code." if check else 1)


if __name__ == "__main__":
    main()
