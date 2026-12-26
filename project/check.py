# /// script
# requires-python = ">=3.11"
# ///
"""Check the code as strictly as the branch requires.

    uv run .smia/check.py
    uv run .smia/check.py --level main

main      tests, 90% coverage, documents that build, formatting and documentation
          Anything that fails stops the merge.
dev       tests, 80% coverage and documents that build
          Anything that fails is a warning, and stops nothing.
others    nothing is required, but you see what dev would say

A pull request is checked as the branch it goes to. To change the limits, add
this at the end of smia.toml:

    [check]
    coverage_dev = 80
    coverage_main = 90

CHANGELOG.md should say what changed. You are reminded of it, on every branch,
but it never stops anything.

Python parts, C parts and the LaTeX documents that use the shared style are
checked so far. The others are listed as not checked.
"""

import argparse
import json
import math
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True  # Keeps a cache folder out of .smia.

from build import find_documents
from changelog import remind

REPOSITORY = Path(__file__).resolve().parent.parent
COVERAGE = {"dev": 80, "main": 90}
PYTEST_COV = "pytest-cov==7.1.0"
RUFF = "ruff@0.17.8"
GCOVR = "gcovr@8.9"
# A description on every public module, class, method, function and package.
DESCRIPTIONS = "D100,D101,D102,D103,D104"
NOT_CHECKED = ".smia/not_checked.json"  # The folders that can hold parts nothing checks.
UNFINISHED = (
    "in one sentence",
    "Describe this part here",
    "Describe this project here",
    "Write here. Links such as",
)  # Text from the templates.
NO_TESTS = 5  # What pytest returns when it finds none.
MEASURE = "-DCMAKE_C_FLAGS_DEBUG=-g -O0 --coverage"  # Makes a C program count the lines it runs.
# What LaTeX writes in its log about a \ref or \cite that leads nowhere.
MISSING_REFERENCE = re.compile(r"(Reference|Citation) [`'](.+?)' .*?undefined")


def run(*command: object, **options: object) -> subprocess.CompletedProcess:
    """Run a command in the repository and keep what it printed."""
    return subprocess.run(
        [str(part) for part in command],
        cwd=options.pop("cwd", REPOSITORY),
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
    missing = {file: values["missing_lines"] for file, values in measured["files"].items()}
    return coverage_problems(measured["totals"]["percent_covered"], limit, missing)


def coverage_problems(percent: float, limit: float, untested: dict[str, list[int]]) -> list[str]:
    """Compare the coverage with the limit, and show the lines that no test uses."""
    # Rounded down, so 79.96 is not shown as the 80 it did not reach.
    covered = math.floor(percent * 10) / 10
    print(f"  tests passed, {covered:g}% covered")
    if covered >= limit:
        return []
    missing = [
        f"{Path(file).as_posix()}: lines {as_ranges(lines)}"
        for file, lines in untested.items()
        if lines
    ]
    return [
        f"{covered:g}% is covered by tests, and {limit:g}% is needed. Not tested:\n"
        + indented("\n".join(missing))
    ]


def build_c(build: Path) -> tuple[str, Path | None]:
    """Build every C part in a folder of its own, and return what went wrong.

    The second value is the compiler, if it can measure coverage.
    """
    configure = [
        *("cmake", "--preset", "check", "-S", REPOSITORY / "c", "-B", build),
        f"-DCMAKE_RUNTIME_OUTPUT_DIRECTORY={(build / 'bin').as_posix()}",
        f"-DCMAKE_RUNTIME_OUTPUT_DIRECTORY_DEBUG={(build / 'bin').as_posix()}",
    ]
    result = run(*configure, cwd=REPOSITORY / "c")
    if result.returncode:
        return (
            f"CMake could not set up the C parts\n{indented(result.stdout + result.stderr)}",
            None,
        )
    found = next(build.glob("CMakeFiles/*/CMakeCCompiler.cmake")).read_text(encoding="utf-8")
    values = dict(re.findall(r'^set\((\w+) "(.*)"\)$', found, re.MULTILINE))
    compiler = None
    if values.get("CMAKE_C_COMPILER_FRONTEND_VARIANT", "GNU") == "GNU" and re.search(
        "GNU|Clang", values["CMAKE_C_COMPILER_ID"]
    ):
        compiler = Path(values["CMAKE_C_COMPILER"])
        run(*configure, MEASURE, cwd=REPOSITORY / "c")
    result = run("cmake", "--build", build, "--config", "Debug")
    if result.returncode:
        return f"the C parts do not build\n{indented(result.stdout + result.stderr)}", None
    return "", compiler


def c_problems(part: Path, build: Path, compiler: Path | None, limit: float) -> list[str]:
    """Run the tests of a C part, and measure how much of its code they use."""
    # Other parts can use this one, and only its own tests count.
    for counted in build.rglob("*.gcda"):
        counted.unlink()
    result = run(
        *("ctest", "--test-dir", build / part.name, "--build-config", "Debug"),
        *("--output-on-failure", "--no-tests=error", "--timeout", 300),
    )
    if "No tests were found" in result.stdout + result.stderr:
        return ["there are no tests"]
    if result.returncode:
        return [f"the tests failed\n{indented(result.stdout + result.stderr)}"]
    if not compiler:
        print("  tests passed")
        print("  NOT MEASURED: coverage needs GCC or Clang. GitHub measures it.")
        return []
    return c_coverage_problems(part, build, compiler, limit)


def c_coverage_problems(part: Path, build: Path, compiler: Path, limit: float) -> list[str]:
    """Measure which lines in src the tests used. The function main is left out."""
    reader = "gcov"
    if "clang" in run(compiler, "--version").stdout:
        reader = "llvm-cov"
    # The compiler knows which reader belongs to it.
    path = Path(run(compiler, f"-print-prog-name={reader}").stdout.strip() or reader).as_posix()
    command = shlex.quote(path) + (" gcov" if reader == "llvm-cov" else "")
    result = run(
        *("uvx", "--quiet", GCOVR, "--root", REPOSITORY, "--gcov-executable", command),
        *("--filter", re.escape((part / "src").as_posix()) + "/", "--json", "-"),
        build / part.name,
    )
    if result.returncode:
        return [f"the coverage could not be measured\n{indented(result.stderr)}"]
    commands = json.loads((build / "compile_commands.json").read_text(encoding="utf-8"))
    built = {Path(command["file"]).resolve() for command in commands}
    files = {file["file"]: file for file in json.loads(result.stdout)["files"]}
    problems = [
        f"{name_of(file)} is not in {name_of(part / 'CMakeLists.txt')}, so nothing builds it"
        for file in sorted(part.glob("src/**/*.c"))
        if file not in built
    ]
    counts = {name: lines_outside_main(file) for name, file in files.items()}
    every = [count for lines in counts.values() for count in lines.values()]
    if not every:
        return [*problems, "there is no code in src to test, apart from main"]
    untested = {
        name: sorted(line for line, count in lines.items() if not count)
        for name, lines in counts.items()
    }
    used = 100 * sum(1 for count in every if count) / len(every)
    return problems + coverage_problems(used, limit, untested)


def lines_outside_main(file: dict) -> dict[int, int]:
    """Return how often each line ran, without main, which a test program can't call."""
    starts = sorted((function["lineno"], function["name"]) for function in file["functions"])
    counts: dict[int, int] = {}
    for line in file["lines"]:
        number = line["line_number"]
        owner = [name for start, name in starts if start <= number][-1:]
        if owner != ["main"]:
            counts[number] = max(counts.get(number, 0), line["count"])
    return counts


def document_problems(document: Path) -> list[str]:
    """Build a document, and find references that lead nowhere."""
    result = run(sys.executable, REPOSITORY / ".smia/build.py", document)
    if result.returncode:
        return [f"it does not build\n{indented(result.stdout + result.stderr)}"]
    print("  built")
    log = document.parent / "build" / f"{document.stem}.log"
    return missing_references(log.read_text(encoding="utf-8", errors="replace"))


def missing_references(log: str) -> list[str]:
    """Return a problem for the references and sources that LaTeX did not find."""
    # LaTeX can split a line after 79 characters.
    text = re.sub(r"(?<=^.{79})\n", "", log, flags=re.MULTILINE)
    names = {f"{kind.lower()} {name}" for kind, name in MISSING_REFERENCE.findall(text)}
    if names:
        return ["references lead nowhere:\n" + indented("\n".join(sorted(names)))]
    if "There were undefined" in text:
        return ["references lead nowhere. The log in the build folder has more"]
    return []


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


def check_python(level: str, limit: float, stops: bool) -> tuple[list[str], int]:
    """Check every Python part. Return their names, and how many problems there are."""
    parts, failures = [], 0
    for part in sorted(path.parent for path in REPOSITORY.glob("python/*/pyproject.toml")):
        parts.append(name_of(part))
        print(f"\n{parts[-1]}", flush=True)
        problems = test_problems(part, limit)
        if level == "main":
            problems += documentation_problems(part)
        failures += show(problems, stops)
    return parts, failures


def check_c(level: str, limit: float, stops: bool) -> tuple[list[str], int]:
    """Check every C part. Return their names, and how many problems there are."""
    parts = sorted(path.parent for path in REPOSITORY.glob("c/*/CMakeLists.txt"))
    names, failures = [name_of(part) for part in parts], 0
    if not parts:
        return [], 0
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        build = Path(temporary).resolve()
        if shutil.which("cmake"):
            broken, compiler = build_c(build)
        else:
            broken, compiler = "CMake was not found, so the C parts could not be checked", None
        if broken:
            print("\nc", flush=True)
            failures += show([broken], stops)
        for part in parts:
            print(f"\n{name_of(part)}", flush=True)
            if broken:
                print("  NOT CHECKED, because of the problem above")
                continue
            problems = c_problems(part, build, compiler, limit)
            if level == "main":
                problems += unfinished_texts([part / "README.md"])
            failures += show(problems, stops)
    return names, failures


def check_documents(level: str, stops: bool) -> tuple[list[str], int]:
    """Build every document. Return their names, and how many problems there are."""
    documents, failures = find_documents(), 0
    for document in documents:
        print(f"\n{name_of(document)}", flush=True)
        problems = document_problems(document)
        if level == "main":
            problems += unfinished_texts([document])
        failures += show(problems, stops)
    return [name_of(document) for document in documents], failures


def main() -> None:
    """Check every part that can be checked, and say plainly what failed."""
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

    needs = f"tests, {limit:g}% coverage, documents that build" + (
        ", formatting, documentation" * (level == "main")
    )
    if stops:
        print(f"Checking as main: {needs}.")
    elif required:
        print(f"Checking as dev: {needs}. Problems are warnings, and stop nothing.")
    else:
        print(f"Nothing is required on the branch '{current}'. This is what dev needs: {needs}.")

    results = [
        check_python(level, limit, stops),
        check_c(level, limit, stops),
        check_documents(level, stops),
    ]
    checked = [name for names, _ in results for name in names]
    failures = sum(count for _, count in results)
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
        and not any(f"{name}/".startswith(f"{name_of(path)}/") for name in checked)
    ]
    print()
    if not checked:
        print("There is nothing to check yet.")
    if others:
        print(f"NOT CHECKED, because smia can't check them so far: {', '.join(others)}")
        warn("Not checked by smia", ", ".join(others))
    if not failures and not checked:
        print("Nothing failed, but nothing was checked.")
    elif not failures:
        print(f"Passed for {level}{', apart from what was not checked' if others else ''}.")
    elif stops:
        sys.exit(f"Failed for main: {failures} to fix.")
    elif required:
        warn(f"{failures} to fix", "The code is on its way to dev, so nothing is stopped.")
        print(f"WARNING: {failures} to fix before this can go to main.")
    else:
        print(f"Before this goes to dev: {failures} to fix.")


if __name__ == "__main__":
    main()
