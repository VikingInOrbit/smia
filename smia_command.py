"""The smia command, which works from any folder.

Anywhere:
  smia new FOLDER --style NAME --license NAME    make a repository
  smia adopt FOLDER --style NAME                 add smia to an old one
  smia reload FOLDER                             update another repository

Anywhere in a project:
  smia add KIND NAME      add a part, such as: smia add python my_program
  smia update             bring the project in line with smia.toml
  smia build [FILE]       build the documents
  smia check              check the code as strictly as the branch requires
  smia format [--check]   format the code, or only check it
  smia changelog NAME     start an entry in CHANGELOG.md for what you change
  smia version            show the versions that GitHub gave the project and its parts
"""

import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
FROM_ANYWHERE = {"new", "adopt", "reload"}
IN_A_PROJECT = {"add", "update", "build", "check", "format", "version", "changelog"}


def find_project(start: Path) -> Path | None:
    """Return the closest folder, from start and upwards, that has a smia.toml."""
    return next(
        (folder for folder in (start, *start.parents) if (folder / "smia.toml").is_file()), None
    )


def script_call(command: str, arguments: list[str]) -> list[str]:
    """Return the call that does the work.

    In a project that is its own script, so a project that names a version acts
    the same here as on GitHub and on computers without this command.
    """
    if command == "reload" and not [text for text in arguments if not text.startswith("--")]:
        command = "update"
    if command in FROM_ANYWHERE:
        return [str(BASE / "smia.py"), command, *arguments]
    project = find_project(Path.cwd())
    if project is None:
        sys.exit(
            "This folder is not in a project made with smia. Go to one first, or make "
            "one with: smia new"
        )
    script = project / ".smia" / f"{command}.py"
    if script.is_file():
        return [str(script), *arguments]
    if command == "update":
        return [str(BASE / "smia.py"), "reload", str(project), *arguments]
    sys.exit(
        f"This project can't do that yet: it has no .smia/{command}.py. Run this first: smia update"
    )


def main() -> None:
    """Run one command and pass on its exit code."""
    command, arguments = (sys.argv[1:2] or ["--help"])[0], sys.argv[2:]
    if command in {"--help", "-h", "help"}:
        print(f"{__doc__}\nsmia is in {BASE}")
        return
    if command not in FROM_ANYWHERE | IN_A_PROJECT:
        sys.exit(f"There is no command '{command}'.\n\n{__doc__}")
    call = [sys.executable, *script_call(command, arguments)]
    sys.exit(subprocess.run(call, check=False).returncode)


if __name__ == "__main__":
    main()
