# /// script
# requires-python = ">=3.11"
# ///
"""Set this repository up again from its smia.toml.

    uv run .smia/update.py

It brings the style, license and formatting rules in line with the settings, and can be run
again at any time. The smia line says where smia is. With a
smia_version line too, that version is downloaded to a temporary folder.
Without one, it is a folder on this computer and is used as it is now.
"""

import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path


class DownloadError(Exception):
    """A version could not be downloaded. Nothing was changed."""


def download(
    source: str, version: str, folder: Path, environment: dict[str, str] | None = None
) -> None:
    """Get one tagged version of smia or of a style."""
    command = [
        "git",
        "-c",
        "advice.detachedHead=false",
        "clone",
        "--quiet",
        "--depth=1",
        f"--branch={version}",
        "--",
        source,
        str(folder),
    ]
    result = subprocess.run(
        command,
        cwd=folder.parent,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode:
        raise DownloadError(
            f"Could not get version {version} from {source}. "
            f"Nothing was changed.\n{result.stderr.strip()}"
        )
    # A branch can change later, so only a tag gives the same style every time.
    tag = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", f"refs/tags/{version}"],
        cwd=folder,
        capture_output=True,
        check=False,
    )
    if tag.returncode:
        raise DownloadError(f"{version} is a branch, not a version tag. Nothing was changed.")


def use_newest_addresses(folder: Path) -> None:
    """Take the list of styles from the newest smia, because a style can move."""
    # Not from the default branch, because that can be dev.
    subprocess.run(
        ["git", "fetch", "--quiet", "--depth=1", "origin", "main"],
        cwd=folder,
        capture_output=True,
        check=True,
    )
    styles = subprocess.run(
        ["git", "show", "FETCH_HEAD:styles.toml"], cwd=folder, capture_output=True, check=True
    ).stdout
    (folder / "styles.toml").write_bytes(styles)


def run_smia(repository: Path, command: str, arguments: list[str]) -> int:
    """Run a command from the smia that the settings name, and return its exit code."""
    settings = tomllib.loads((repository / "smia.toml").read_text(encoding="utf-8-sig"))
    source, version = settings.get("smia"), settings.get("smia_version")
    if not source:
        sys.exit("smia.toml needs a smia line that says where smia is.")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        folder = Path(source)
        if version:
            print(f"Using smia {version}.", flush=True)
            folder = Path(temporary) / "smia"
            try:
                download(source, version, folder)
            except DownloadError as error:
                sys.exit(str(error))
            use_newest_addresses(folder)
        elif not (folder / "smia.py").is_file():
            sys.exit(
                f"smia is not in {source}. Correct the smia line in smia.toml, "
                "or add a smia_version line if it is a Git address."
            )
        call = [sys.executable, str(folder / "smia.py"), command, str(repository), *arguments]
        return subprocess.run(call, check=False).returncode


def main() -> None:
    """Reload this repository, or the one that is named."""
    extra = [argument for argument in sys.argv[1:] if argument.startswith("--")]
    folders = [argument for argument in sys.argv[1:] if not argument.startswith("--")]
    default = Path(__file__).resolve().parent.parent
    repository = Path(folders[0]).resolve() if folders else default
    sys.exit(run_smia(repository, "reload", ["--from-this-folder", *extra]))


if __name__ == "__main__":
    main()
