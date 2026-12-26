# /// script
# requires-python = ">=3.11"
# ///
"""Build the LaTeX documents in this repository that use the shared style.

    uv run .smia/build.py                       every document
    uv run .smia/build.py path/to/report.tex    one document
    uv run .smia/build.py --list                only show their paths

Each PDF is saved in a build folder beside its document.
"""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

STYLE_FOLDER = Path(__file__).resolve().parent
REPOSITORY = STYLE_FOLDER.parent
USES_STYLE = re.compile(r"^\s*\\documentclass(\[[^\]]*\])?\{smia\}", re.MULTILINE)
MAX_RUNS = 5


def find_documents() -> list[Path]:
    """Find every document in the repository that uses the shared class."""
    return [
        path
        for path in sorted(REPOSITORY.rglob("*.tex"))
        if not {"build", ".git"} & set(path.relative_to(REPOSITORY).parts)
        and USES_STYLE.search(path.read_text(encoding="utf-8", errors="replace"))
    ]


def run(command: list[str], folder: Path) -> str:
    """Run a LaTeX tool and return what it printed. Stop if it fails."""
    # The empty last entry keeps LaTeX's own search folders.
    search = os.pathsep.join([str(STYLE_FOLDER), os.environ.get("TEXINPUTS", ""), ""])
    result = subprocess.run(
        command,
        cwd=folder,
        # Long lines stay whole in the log, where the check looks for missing references.
        env=os.environ | {"TEXINPUTS": search, "max_print_line": "1000"},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode:
        sys.exit(f"{result.stdout[-3000:]}\n{result.stderr[-1000:]}\n{command[0]} failed.")
    return result.stdout


def build(document: Path) -> Path:
    """Build one document and return the path of its PDF."""
    folder = document.parent
    output = folder / "build"
    output.mkdir(exist_ok=True)
    (output / ".gitignore").write_text("*\n", encoding="utf-8")
    # LaTeX can't make folders for chapters that are added with \include.
    for chapter in folder.rglob("*.tex"):
        if "build" not in chapter.relative_to(folder).parts:
            (output / chapter.parent.relative_to(folder)).mkdir(parents=True, exist_ok=True)

    latex = [
        "xelatex",
        "-interaction=nonstopmode",
        "-halt-on-error",
        "-output-directory=build",
        document.name,
    ]
    helpers = [output / f"{document.stem}{ending}" for ending in (".aux", ".toc", ".out", ".bbl")]

    def contents() -> list[bytes]:
        return [path.read_bytes() if path.exists() else b"" for path in helpers]

    run(latex, folder)
    if (output / f"{document.stem}.bcf").exists():
        run(["biber", "--input-directory=build", "--output-directory=build", document.stem], folder)
    elif b"\\bibdata" in helpers[0].read_bytes():
        run(["bibtex", f"build/{document.stem}"], folder)
    # Page numbers and references are right when a run changes nothing.
    for _ in range(MAX_RUNS - 1):
        before = contents()
        run(latex, folder)
        if contents() == before:
            break
    return output / f"{document.stem}.pdf"


def main() -> None:
    """Build the named documents, or every document."""
    if sys.argv[1:] == ["--list"]:
        print(*find_documents(), sep="\n", end="")
        return
    if shutil.which("xelatex") is None:
        sys.exit("XeLaTeX was not found. Install MiKTeX or TeX Live, then open a new terminal.")
    documents = [Path(name).resolve() for name in sys.argv[1:]] or find_documents()
    if not documents:
        print("No document here uses \\documentclass{smia} yet.")
    for document in documents:
        if not document.is_file():
            sys.exit(f"There is no file {document}.")
        print(f"Building {document.name} ...", flush=True)
        print(f"Saved {build(document)}")


if __name__ == "__main__":
    main()
