# /// script
# requires-python = ">=3.11"
# ///
"""Check the code as strictly as the branch requires.

    uv run .smia/check.py
    uv run .smia/check.py --level main

main      tests, 90% coverage, formatting and documentation
          Anything that fails stops the merge.
dev       tests and 80% coverage
          Anything that fails is a warning, and stops nothing.
others    nothing is required, but you see what dev would say

A pull request is checked as the branch it goes to. To change the limits, add
this at the end of smia.toml:

    [check]
    coverage_dev = 80
    coverage_main = 90

CHANGELOG.md should say what changed. You are reminded of it, on every branch,
but it never stops anything.

Only Python parts are checked so far. The others are listed as not checked.
"""

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True  # Keeps a cache folder out of .smia.

from changelog import remind

REPOSITORY = Path(__file__).resolve().parent.parent
COVERAGE = {"dev": 80, "main": 90}
PYTEST_COV = "pytest-cov==7.1.0"
RUFF = "ruff@0.17.8"
# A description on every public module, class, method, function and package.
DESCRIPTIONS = "D100,D101,D102,D103,D104"
NOT_CHECKED = ".smia/not_checked.json"  # The folders of the kinds that can't be checked.
UNFINISHED = (
    "in one sentence",
    "Describe this part here",
    "Describe this project here",
)  # Text from the templates.
NO_TESTS = 5  # What pytest returns when it finds none.


def run(*command: object, **options: object) -> subprocess.CompletedProcess:
    """Run a command in the repository and keep what it printed."""
    return subprocess.run(
        [str(part) for part in command],
        cwd=REPOSITORY,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        **options,
    )


def branch() -> str:
    """Return the branch, or on GitHub the one that a pull request goes to."""
    if "GITHUB_ACTIONS" in os.environ:
        return os.environ.get("GITHUB_BASE_REF") or os.environ.get("GITHUB_REF_NAME", "")
    return run("git", "branch", "--show-current").stdout.strip()


def coverage_limits() -> dict[str, float]:
    """Return the limits, with the project's own choices."""
    settings = tomllib.loads((REPOSITORY / "smia.toml").read_text(encoding="utf-8-sig"))
    chosen = settings.get("check", {})
    limits = {level: chosen.get(f"coverage_{level}", COVERAGE[level]) for level in COVERAGE}
    if not all(type(limit) in (int, float) and 0 <= limit <= 100 for limit in limits.values()):
        sys.exit("The coverage limits in smia.toml must be numbers from 0 to 100.")
    return limits


def name_of(path: Path) -> str:
    """Return a path as seen from the repository."""
    return path.relative_to(REPOSITORY).as_posix()


def indented(text: str) -> str:
    """Move text to the right, under the line it belongs to."""
    return "\n".join(f"      {line}" for line in text.strip().splitlines())


def as_ranges(lines: list[int]) -> str:
    """Write line numbers briefly, such as 3-5, 9."""
    ranges: list[list[int]] = []
    for line in lines:
        if ranges and line == ranges[-1][1] + 1:
            ranges[-1][1] = line
        else:
            ranges.append([line, line])
    return ", ".join(str(first) if first == last else f"{first}-{last}" for first, last in ranges)


def written_by_smia(part: Path) -> list[str]:
    """Return the code in a part that smia wrote, which is tested there and not here."""
    record = json.loads((REPOSITORY / ".smia/installed.json").read_text(encoding="utf-8"))
    return [name for name in record if name.startswith(f"{name_of(part)}/src/")]


def screen() -> list[str]:
    """Return what gives tests that open windows a screen, where there is none, as on GitHub."""
    if sys.platform != "linux" or os.environ.get("DISPLAY") or not shutil.which("xvfb-run"):
        return []
    return ["xvfb-run", "--auto-servernum"]


def test_problems(part: Path, limit: float) -> list[str]:
    """Run the tests of a part, and measure how much of its code they use."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        report, settings = Path(temporary) / "coverage.json", Path(temporary) / "coveragerc"
        omitted = "".join(f"\n    */{name}" for name in written_by_smia(part))
        settings.write_text(
            f"[run]\nomit ={omitted}\n[report]\nexclude_also = if __name__ == .__main__.:\n"
        )
        result = run(
            *screen(),
            *("uv", "run", "--quiet", "--all-packages", "--with", PYTEST_COV, "pytest", part, "-q"),
            *(f"--cov={part / 'src'}", f"--cov-config={settings}", f"--cov-report=json:{report}"),
            env=os.environ | {"COVERAGE_FILE": str(Path(temporary) / "data")},
        )
        if result.returncode == NO_TESTS:
            return ["there are no tests"]
        if result.returncode:
            return [f"the tests failed\n{indented(result.stdout + result.stderr)}"]
        measured = json.loads(report.read_text(encoding="utf-8")) if report.exists() else {}
    if not measured:
        return ["the tests use none of the code in src"]
    # Rounded down, so 79.96 is not shown as the 80 it did not reach.
    covered = math.floor(measured["totals"]["percent_covered"] * 10) / 10
    print(f"  tests passed, {covered:g}% covered")
    if covered >= limit:
        return []
    missing = [
        f"{Path(file).as_posix()}: lines {as_ranges(values['missing_lines'])}"
        for file, values in measured["files"].items()
        if values["missing_lines"]
    ]
    return [
        f"{covered:g}% is covered by tests, and {limit:g}% is needed. Not tested:\n"
        + indented("\n".join(missing))
    ]


def documentation_problems(part: Path) -> list[str]:
    """Find public code without a description, and texts that nobody has written yet."""
    problems = unfinished_texts(
        [part / "README.md", part / "pyproject.toml", *sorted(part.glob("src/*/__init__.py"))]
    )
    result = run(
        *("uvx", "--quiet", RUFF, "check", "--isolated", f"--select={DESCRIPTIONS}"),
        *(f"--exclude={name}" for name in written_by_smia(part)),
        *("--output-format=json", part / "src"),
    )
    if result.returncode not in (0, 1):
        return [*problems, f"the descriptions could not be checked\n{indented(result.stderr)}"]
    missing = [
        f"{name_of(Path(found['filename']))}:{found['location']['row']}: {found['message']}"
        for found in json.loads(result.stdout)
    ]
    if missing:
        problems.append("descriptions are missing\n" + indented("\n".join(missing)))
    return problems


def unfinished_texts(files: list[Path]) -> list[str]:
    """Find files that are missing, empty or still have the text they started with."""
    problems = []
    for file in files:
        text = file.read_text(encoding="utf-8") if file.is_file() else ""
        if not text.strip():
            problems.append(f"{name_of(file)} is missing or empty")
        elif any(start in text for start in UNFINISHED):
            problems.append(f"{name_of(file)} still has its example text")
    return problems


def formatting_problems() -> list[str]:
    """Run the formatting check on every part."""
    result = run(sys.executable, REPOSITORY / ".smia/format.py", "--check")
    if result.returncode == 0:
        return []
    return [f"the code is not formatted. Run: uv run .smia/format.py\n{indented(result.stdout)}"]


def show(problems: list[str], stops: bool) -> int:
    """Show the problems, and return how many there are."""
    for problem in problems:
        print(f"  {'FAILED' if stops else 'WARNING'}: {problem}")
    if not problems:
        print("  ok")
    return len(problems)


def warn(title: str, text: str) -> None:
    """Show a warning on the run's page on GitHub."""
    if "GITHUB_ACTIONS" in os.environ:
        print(f"::warning title={title}::{text.replace('%', '%25').replace(chr(10), '%0A')}")


def main() -> None:
    """Check every Python part, and say plainly what failed."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--level", choices=["dev", "main"], help="check as this branch")
    current = branch()
    chosen = parser.parse_args().level
    required = chosen or (current if current in COVERAGE else None)
    level = required or "dev"
    limit = coverage_limits()[level]

    stops = required == "main"

    needs = f"tests, {limit:g}% coverage" + (", formatting, documentation" * (level == "main"))
    if stops:
        print(f"Checking as main: {needs}.")
    elif required:
        print(f"Checking as dev: {needs}. Problems are warnings, and stop nothing.")
    else:
        print(f"Nothing is required on the branch '{current}'. This is what dev needs: {needs}.")

    failures = 0
    parts = sorted(path.parent for path in REPOSITORY.glob("python/*/pyproject.toml"))
    for part in parts:
        print(f"\n{name_of(part)}", flush=True)
        problems = test_problems(part, limit)
        if level == "main":
            problems += documentation_problems(part)
        failures += show(problems, stops)
    if level == "main":
        print("\nThe whole repository", flush=True)
        problems = formatting_problems() + unfinished_texts([REPOSITORY / "README.md"])
        failures += show(problems, stops)

    remind()

    others = [
        name_of(path)
        for kind in json.loads((REPOSITORY / NOT_CHECKED).read_text(encoding="utf-8"))
        for path in sorted((REPOSITORY / kind).glob("*/"))
        if path.name != "build"
    ]
    print()
    if not parts:
        print("There is no Python code to check yet.")
    if others:
        print(f"NOT CHECKED, because only Python is so far: {', '.join(others)}")
        warn("Not checked by smia", ", ".join(others))
    if not failures and not parts:
        print("Nothing failed, but no code was checked.")
    elif not failures:
        print(f"Passed for {level}{', Python parts only' if others else ''}.")
    elif stops:
        sys.exit(f"Failed for main: {failures} to fix.")
    elif required:
        warn(f"{failures} to fix", "The code is on its way to dev, so nothing is stopped.")
        print(f"WARNING: {failures} to fix before this can go to main.")
    else:
        print(f"Before this goes to dev: {failures} to fix.")


if __name__ == "__main__":
    main()
