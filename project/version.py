# /// script
# requires-python = ">=3.11"
# ///
"""Show the versions of this project and of each part.

    uv run .smia/version.py
    uv run .smia/version.py project major

GitHub gives out the versions, as Git tags, for the project and each part that
changed. A version is MAJOR.MINOR.PATCH:

patch     a merge to dev, or an urgent fix that goes straight to main
minor     a merge from dev to main
major     a merge to main that you decide is one, because those who use it have
          to change something, or because it is a big step

Versions from dev are previews: their checks may have failed. Versions from main
have passed.

For a major version, run the second line on dev before the merge to main. It
raises the number in the project's files, which is the lowest that the next
version from main can get. That number is in pyproject.toml for Python,
library.json for a PlatformIO library, and a file named VERSION for the project
and everything else.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True  # Keeps a cache folder out of .smia.

REPOSITORY = Path(__file__).resolve().parent.parent
PROJECT = "project"
FIRST = "0.1.0"
ATTEMPTS = 3  # To publish, if another merge takes the number first.


def read_version(folder: Path) -> tuple[Path, str] | None:
    """Return the file that holds the version of a folder, and the version."""
    package = folder / "pyproject.toml"
    if package.is_file():
        project = tomllib.loads(package.read_text(encoding="utf-8-sig")).get("project", {})
        if "version" in project or "version" in project.get("dynamic", []):
            return package, project.get("version", "set by its build")
    library = folder / "library.json"
    if library.is_file():
        version = json.loads(library.read_text(encoding="utf-8-sig")).get("version")
        if version:
            return library, version
    plain = folder / "VERSION"
    if plain.is_file():
        return plain, plain.read_text(encoding="utf-8-sig").strip()
    return None


def all_versions() -> dict[str, tuple[Path, str]]:
    """Return the version of the project and of every part."""
    folders = {PROJECT: REPOSITORY}
    folders |= {
        path.relative_to(REPOSITORY).as_posix(): path
        for path in sorted(REPOSITORY.glob("[!.]*/[!.]*/"))
    }
    found = {name: read_version(folder) for name, folder in folders.items()}
    return {name: version for name, version in found.items() if version}


def raised(version: str, bump: str) -> str:
    """Return the next version. The numbers after the raised one become 0."""
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", version)
    if not match:
        sys.exit(
            f"The version '{version}' is not three numbers, such as {FIRST}. Correct it first."
        )
    major, minor, patch = (int(number) for number in match.groups())
    if bump == "major":
        return f"{major + 1}.0.0"
    if bump == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def write_version(file: Path, old: str, new: str) -> None:
    """Put the new version in the file that held the old one."""
    if file.name == "VERSION":
        file.write_bytes(f"{new}\n".encode())
        return
    if file.name == "pyproject.toml":
        # uv also keeps the version in uv.lock.
        name = tomllib.loads(file.read_text(encoding="utf-8-sig"))["project"]["name"]
        command = ["uv", "version", "--quiet", "--no-sync", "--package", name, new]
        result = subprocess.run(
            command, cwd=REPOSITORY, capture_output=True, text=True, encoding="utf-8", check=False
        )
        if result.returncode:
            sys.exit(f"uv could not change the version:\n{result.stderr.strip()}")
        return
    pattern = rf'("version"\s*:\s*"){re.escape(old)}"'
    text = file.read_bytes().decode("utf-8")
    file.write_bytes(re.sub(pattern, rf'\g<1>{new}"', text, count=1).encode())


def choose(wish: str, versions: dict[str, tuple[Path, str]]) -> str:
    """Return the full name of a part. The kind can be left out if only one fits."""
    wish = wish.replace("\\", "/").rstrip("/")
    if wish in versions:
        return wish
    fitting = [name for name in versions if name.endswith(f"/{wish}")]
    if len(fitting) == 1:
        return fitting[0]
    if fitting:
        sys.exit(f"Several parts have that name. Choose one of: {', '.join(fitting)}")
    sys.exit(f"There is no part '{wish}' with a version. Choose one of: {', '.join(versions)}")


# --- Published versions, which are Git tags ----------------------------------


def git(*arguments: str, needed: bool = True) -> str:
    """Run Git in the repository and return what it printed."""
    result = subprocess.run(
        ["git", *arguments],
        cwd=REPOSITORY,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode and needed:
        sys.exit(f"git {arguments[0]} failed: {result.stderr.strip()}")
    return "" if result.returncode else result.stdout.strip()


def tag_of(name: str, version: str) -> str:
    """Return the tag that publishes a version. A part's tag starts with its folder."""
    return f"v{version}" if name == PROJECT else f"{name}/v{version}"


def numbers(version: str) -> tuple[int, ...]:
    """Return the numbers of a version, to compare it with others."""
    return tuple(int(number) for number in version.split("."))


def newest(name: str, *where: str) -> str | None:
    """Return the newest published version, among all or only some of the tags."""
    pattern = re.compile(re.escape(tag_of(name, "")) + r"(\d+\.\d+\.\d+)")
    found = [pattern.fullmatch(tag) for tag in git("tag", "--list", *where).splitlines()]
    return max((match[1] for match in found if match), key=numbers, default=None)


def next_version(name: str, in_file: str, branch: str, bump: str) -> str:
    """Return the version to publish: raised from the newest, or the one in the file."""
    last = newest(name)
    if branch == "dev":
        start = "0.0.0" if in_file == FIRST else in_file
        return raised(last or start, bump)
    if last is None:
        return in_file
    return max(raised(last, bump), in_file, key=numbers)


def last_published(before: str) -> str | None:
    """Return the newest published commit on this branch, from where it was before the merge."""
    known = before.strip("0") and git("cat-file", "-t", before, needed=False) == "commit"
    start = before if known else "HEAD^"
    for commit in git("rev-list", "--first-parent", start, needed=False).splitlines():
        if newest(PROJECT, "--points-at", commit):
            return commit
    return None


def comes_from_dev(before: str, merged: list[str]) -> bool:
    """Tell whether a merge to main brought work from dev."""
    if "dev" in merged:
        return True
    if not git("rev-parse", "--verify", "--quiet", "origin/dev", needed=False):
        return False
    on_dev = set(git("rev-list", "origin/dev").splitlines())
    if git("rev-parse", "HEAD") in on_dev:
        # Either main took over dev as it was, and then dev has given this commit a preview,
        # or dev was made or updated from main after the merge.
        return newest(PROJECT, "--points-at", "HEAD") is not None
    new = set(git("rev-list", f"{before}..HEAD", needed=False).splitlines())
    return bool(new & on_dev)


def versions_to_publish(branch: str, before: str, merged: list[str]) -> dict[str, str]:
    """Return the new version of the project and of each part that changed."""
    if branch == "dev" and git("branch", "--remotes", "--contains", "HEAD", "origin/main"):
        return {}  # A new dev branch, or one that only took over what is on main.
    from_dev = branch == "main" and comes_from_dev(before, merged)
    here = newest(PROJECT, "--points-at", "HEAD")
    # A commit that came from dev as it was can have a preview, and still needs its own version.
    if here and not (from_dev and numbers(here)[2]):
        return {}
    since = last_published(before)
    bump = "minor" if from_dev else "patch"

    chosen = {}
    for name, (_, in_file) in all_versions().items():
        if not re.fullmatch(r"\d+\.\d+\.\d+", in_file):
            print(f"{name} is left out, because its version is not three numbers: {in_file}")
            continue
        folder = "." if name == PROJECT else name
        changed = since is None or git("diff", "--name-only", since, "HEAD", "--", folder)
        if changed or newest(name) is None:
            chosen[name] = next_version(name, in_file, branch, bump)
    return chosen


def publish() -> None:
    """Give out the versions after a merge. GitHub runs this, when the checks are done."""
    branch = os.environ.get("GITHUB_REF_NAME", "")
    if "GITHUB_ACTIONS" not in os.environ or branch not in ("dev", "main"):
        sys.exit("GitHub gives out the versions, after a merge to dev or main.")
    before, merged = os.environ.get("BEFORE", ""), os.environ.get("MERGED", "").split()
    since = last_published(before)
    for _ in range(ATTEMPTS):
        chosen = versions_to_publish(branch, before, merged)
        if not chosen:
            print("Nothing new to publish.")
            return
        tags = [tag_of(name, version) for name, version in chosen.items()]
        for tag in tags:
            git("tag", tag)
        refs = [f"refs/tags/{tag}" for tag in tags]
        result = subprocess.run(
            ["git", "push", "--atomic", "origin", *refs], cwd=REPOSITORY, check=False
        )
        if result.returncode == 0:
            kind = "Published from main" if branch == "main" else "Previews from dev"
            text = "\n".join([f"{kind}:", "", *(f"- {tag}" for tag in tags)])
            print(text)
            if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
                with Path(summary).open("a", encoding="utf-8") as file:
                    file.write(f"{text}\n")
            if branch == "main" and PROJECT in chosen:
                release_on_github(chosen[PROJECT], since)
            return
        # A merge to the other branch may have taken a number in the meantime.
        git("tag", "--delete", *tags)
        git("fetch", "--tags", "origin")
    sys.exit("The versions could not be published. The reason is above.")


def main_branch() -> str | None:
    """Return the name of main, as it is on GitHub if that is known."""
    for name in ("origin/main", "main"):
        if git("rev-parse", "--verify", "--quiet", name, needed=False):
            return name
    return None


def release_on_github(version: str, since: str | None) -> None:
    """Show the new entries of the changelog under Releases. The tag is there already."""
    from changelog import new_entries  # It needs this file, so it can't be at the top.

    entries = [entry for entry in new_entries(since) if entry.written()]
    if not entries:
        return
    title = f"{tag_of(PROJECT, version)} {', '.join(entry.name for entry in entries)}"
    several = len(entries) > 1
    notes = "\n\n".join(
        f"## {entry.name}\n\n{entry.text()}" if several else entry.text() for entry in entries
    )
    command = ["gh", "release", "create", tag_of(PROJECT, version), "--verify-tag"]
    result = subprocess.run(
        [*command, "--title", title, "--notes-file", "-"],
        cwd=REPOSITORY,
        input=notes,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if result.returncode:
        print("::warning title=No release::The version is published, but not its changelog.")


def show_versions(versions: dict[str, tuple[Path, str]]) -> None:
    """Print a table with the newest version from main, and the preview if it is newer."""
    branch = main_branch()
    rows = [("", "main", "dev")]
    for name, (_, in_file) in versions.items():
        last = newest(name)
        released = newest(name, "--merged", branch) if branch else None
        preview = last if last != released else None
        rows.append((name, released or ("-" if last else f"({in_file})"), preview or ""))
    width = max(len(row[0]) for row in rows)
    for name, released, preview in rows:
        print(f"{name:{width}}  {released:8}  {preview}".rstrip())
    print(
        "\nFrom the tags on this computer. To get the newest: git fetch --tags\n"
        "A number in brackets is not published yet."
    )


def main() -> None:
    """Show every version, or raise one."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("part", nargs="?", help=f"'{PROJECT}', or a part such as python/my_program")
    parser.add_argument("bump", nargs="?", choices=["major", "minor", "patch"])
    parser.add_argument("--publish", action="store_true", help="only for GitHub")
    options = parser.parse_args()
    if options.publish:
        publish()
        return
    versions = all_versions()
    if options.part is None:
        show_versions(versions)
        return
    name = choose(options.part, versions)
    if options.bump is None:
        show_versions({name: versions[name]})
        return
    file, in_file = versions[name]
    raised(in_file, "patch")  # Stops if it is not three numbers.
    old = max(in_file, newest(name) or in_file, key=numbers)
    new = raised(old, options.bump)
    write_version(file, in_file, new)
    print(
        f"{name}: the next version from main will be {new} or higher. The number is in "
        f"{file.relative_to(REPOSITORY).as_posix()}.\n"
        "Commit it. GitHub publishes it after the merge to main. Without GitHub, use a tag:\n"
        f"  git tag {tag_of(name, new)}"
    )


if __name__ == "__main__":
    main()
