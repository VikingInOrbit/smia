# /// script
# requires-python = ">=3.11"
# ///
"""Start repositories, add parts to them, and keep their shared files up to date.

uv run smia.py new ../my_report --style test --license MIT
uv run smia.py add ../my_report tex report
uv run smia.py reload ../my_report
uv run smia.py adopt ../old_repository --style test
"""

import argparse
import base64
import difflib
import hashlib
import json
import keyword
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import app_style
from project.update import DownloadError, download
from project.version import FIRST, read_version

BASE = Path(__file__).resolve().parent
SETTINGS = "smia.toml"
INSTALLED = ".smia"
LOOK = BASE / "apps/tkinter/look.py"
RECORD = f"{INSTALLED}/installed.json"
NOT_CHECKED = f"{INSTALLED}/not_checked.json"
BRANCH = "smia-style"
WORKFLOW = ".github/workflows/update-style.yml"
CHECK = ".github/workflows/check.yml"
# Earlier check workflows. They are replaced if nobody changed them.
OLD_CHECKS = {
    "7a0cbd0214c205784a9f4b6be387f6301c012ecab46414068443592362245464",
    "b2715a04cb44e035c3f9d6ad663e59f79067f89bd1bf7c441fbbd2e9444cdf46",
    "945852d457df2c475a113c62b3b4afd36a1cf90d729ce16813433b3c607bbfe8",
    "3b8e06ecd66425a3eb5765d56a58dddaf8008f7b5bbf222df6f2a119f0d6827d",
    "1062e252aca84622344ed3ef4ced77cd76cb32af7420e6e012b2c63b5b27e2e3",
}
STYLES = tomllib.loads((BASE / "styles.toml").read_text(encoding="utf-8-sig"))
LICENSES = sorted(path.stem for path in (BASE / "licenses").glob("*.txt"))
# A kind in parts comes with starting code. One in kinds is only a folder with rules for
# Git so far, described in a small file, until it gets real support in parts.
SUPPORTED = sorted(path.name for path in (BASE / "parts").iterdir() if path.is_dir())
SHIMS = sorted(path.stem for path in (BASE / "kinds").glob("*.toml"))
KINDS = sorted(SUPPORTED + SHIMS)
CHECKED = {"python"}  # The kinds whose folders check.py checks in full.
# The folder is named after the language, and the kind after what people type.
FOLDERS = {"tex": "latex"}
# For each kind: where its formatting rules go, and where they are in the Toolbox.
RULES = {
    "python": ("python/ruff.toml", "python/ruff.toml"),
    "c": ("c/.clang-format", "c/.clang-format"),
    "platformio": ("platformio/.clang-format", "cpp/.clang-format"),
    "stm32": ("stm32/@name@/app/.clang-format", "c/.clang-format"),
}
# Names that Windows, CMake or the parts themselves already use.
TAKEN_NAMES = {
    "con",
    "prn",
    "aux",
    "nul",
    "all",
    "build",
    "clean",
    "help",
    "install",
    "main",
    "package",
    "test",
    "tests",
}
# Files that are not text. An .svg file is text.
PICTURES = (".png", ".jpg", ".jpeg")
GITHUB = "https://github.com/"
TOKEN = "STYLE_TOKEN"
LATEX_SPECIAL = str.maketrans(
    {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
)


class Problem(Exception):
    """Something the user has to sort out. Nothing was changed."""


# --- Git ---------------------------------------------------------------------


def git(repository: Path, *arguments: str) -> str:
    """Run Git in a repository and return what it printed."""
    try:
        result = subprocess.run(
            ["git", *arguments],
            cwd=repository,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except FileNotFoundError:
        raise Problem("Git was not found. Install it, then open a new terminal.") from None
    if result.returncode:
        raise Problem(f"git {arguments[0]} failed: {(result.stderr or result.stdout).strip()}")
    return result.stdout.strip()


def git_environment(address: str) -> dict[str, str]:
    """Let Git read a private style when STYLE_TOKEN is set, as on GitHub Actions."""
    environment = {key: value for key, value in os.environ.items() if key != TOKEN}
    token = os.environ.get(TOKEN)
    if token and address.startswith(GITHUB):
        login = base64.b64encode(f"x-access-token:{token}".encode()).decode()
        number = int(environment.get("GIT_CONFIG_COUNT", "0"))
        environment |= {
            "GIT_CONFIG_COUNT": str(number + 1),
            f"GIT_CONFIG_KEY_{number}": f"http.{GITHUB}.extraHeader",
            f"GIT_CONFIG_VALUE_{number}": f"Authorization: Basic {login}",
        }
    return environment


def newest_version(address: str) -> str | None:
    """Return the newest version on a repository's main branch, or None if it has none.

    Versions from dev are previews, so they are not offered. Git gets only the tags of the
    branch that it clones, and here no files.
    """
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        folder = Path(temporary) / "tags.git"
        # The branch is named, because dev can be the default. An old repository may have no main.
        for branch in (["--branch=main"], []):
            result = subprocess.run(
                [
                    *("git", "clone", "--quiet", "--bare", "--single-branch", "--filter=tree:0"),
                    # Git would otherwise copy a folder whole, with the tags of every branch.
                    *("--no-local", *branch, "--", address, str(folder)),
                ],
                env=git_environment(address),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            if result.returncode == 0:
                return newest_tag(folder)
        raise Problem(f"Could not read {address}: {result.stderr.strip()}")


def newest_tag(repository: Path, *where: str) -> str | None:
    """Return the newest version tag, such as v1.4.2, among all or only some of the tags."""
    tags = git(repository, "tag", "--sort=-version:refname", *where, "--list", "v[0-9]*")
    return next((tag for tag in tags.splitlines() if re.fullmatch(r"v\d+\.\d+\.\d+", tag)), None)


def is_committed(repository: Path, name: str) -> bool:
    """Tell whether Git holds this exact version of a file."""
    try:
        git(repository, "ls-files", "--error-unmatch", "--", name)
        return not git(repository, "status", "--porcelain", "--", name)
    except Problem:
        return False


# --- What a repository gets --------------------------------------------------


def read_toml(path: Path) -> dict:
    """Read a settings file, and name the file if it has a mistake."""
    try:
        return tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except tomllib.TOMLDecodeError as error:
        raise Problem(f"{path} has a mistake: {error}") from None


def style_address(name: str) -> tuple[str, bool]:
    """Return where a style lives, and whether that is a folder on this computer.

    A copy in the styles folder comes first, so a change can be tried before it is on GitHub.
    """
    if name not in STYLES:
        raise Problem(f"There is no style '{name}'. Choose one of: {', '.join(STYLES)}")
    address = STYLES[name]
    for folder in (BASE / "styles" / name, BASE / address):
        if (folder / "style.toml").is_file():
            return str(folder.resolve()), True
    if "://" in address or address.startswith("git@"):
        return address, False
    raise Problem(
        f"The style '{name}' should be in the folder {address}, but it is not there. "
        "Correct its line in styles.toml in smia."
    )


def style_settings(name: str) -> dict[str, str]:
    """Return the settings for a new project: the style and its newest version."""
    address, is_folder = style_address(name)
    # Without its own .git, Git would answer for the repository around the folder.
    has_versions = not is_folder or (Path(address) / ".git").exists()
    version = newest_version(address) if has_versions else None
    return {"style": name} | ({"style_version": version} if version else {})


def style_files(settings: dict) -> dict[str, bytes]:
    """Return the files that come from the style repository, in the chosen version."""
    name, version = str(settings.get("style")), settings.get("style_version")
    address, is_folder = style_address(name)
    if version:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
            folder = Path(temporary) / "style"
            try:
                download(address, version, folder, git_environment(address))
            except DownloadError as error:
                hint = (
                    f"\nIf the style is private, this repository needs a secret named {TOKEN}."
                    if "GITHUB_ACTIONS" in os.environ and not os.environ.get(TOKEN)
                    else ""
                )
                raise Problem(f"{error}{hint}") from None
            files = read_style(name, folder, settings)
    elif is_folder:
        files = read_style(name, Path(address), settings)
    else:
        raise Problem(
            f"{SETTINGS} needs a style_version line, such as style_version = "
            f'"{newest_version(address) or "v0.1.0"}".'
        )
    print(f"Style: {name} {version or 'as it is now in ' + address}", flush=True)
    return files


def read_style(name: str, folder: Path, settings: dict) -> dict[str, bytes]:
    """Read a style folder and write its values for each kind of project."""
    if not (folder / "style.toml").is_file():
        raise Problem(f"The style '{name}' has no style.toml.")
    style = read_toml(folder / "style.toml")
    if style.get("placeholder"):
        print(f"Note: '{name}' is a placeholder, not the real look.")
    if style.get("private") and is_public(settings):
        print(
            f"WARNING: '{name}' is a private style, and this repository is not private. "
            "Its logos and fonts would be published. Use another style, or keep the "
            "repository private."
        )
    for role, value in (style.get("colors", {}) | style.get("colors_dark", {})).items():
        if not re.fullmatch("[0-9A-Fa-f]{6}", str(value)):
            raise Problem(f"The colour {role} in the style '{name}' must look like 005049.")
    try:
        for text in app_style.hard_to_read(app_style.app_values(style)["colors"]):
            print(f"Note: in programs, '{name}' has text that is hard to read: {text}.")
        files = {
            "smia-style.tex": style_as_tex(style).encode(),
            "style.json": style_as_json(style).encode(),
            "style.css": style_as_css(style).encode(),
            "logo-symbol.png": (folder / style["logos"]["symbol"]).read_bytes(),
        }
        if background := background_of(style):
            files[background] = (folder / style["background"]["image"]).read_bytes()
        for logo, file in logo_files(style).items():
            source = folder / style["logos"][logo]
            files[file] = source.read_bytes()
            if source.with_suffix(".svg").is_file():
                files[Path(file).stem + ".svg"] = source.with_suffix(".svg").read_bytes()
        return files
    except app_style.StyleError as error:
        raise Problem(f"The style '{name}' has a mistake. {error}") from None
    except KeyError as error:
        raise Problem(f"The style '{name}' has no value for {error}.") from None
    except FileNotFoundError as error:
        raise Problem(f"The style '{name}' has no file {Path(error.filename).name}.") from None


def is_public(settings: dict) -> bool:
    """Tell whether others may see the repository, from its settings or from GitHub."""
    visibility = settings.get("visibility", "public")
    if visibility not in ("private", "public"):
        raise Problem(f'visibility in {SETTINGS} must be "private" or "public".')
    return visibility == "public" or os.environ.get("REPOSITORY_IS_PRIVATE") == "false"


def toolbox_files(names: set[str], chosen: str | None = None) -> dict[str, bytes]:
    """Return files from the Toolbox.

    They are from the chosen version, which is the project's toolbox_version. Without one,
    a copy of the Toolbox in smia comes first, and then the version that this smia names.
    """
    if not names:
        return {}
    toolbox = read_toml(BASE / "toolbox.toml")
    folder = BASE / "toolbox"
    if not folder.is_dir():
        folder = BASE / toolbox["address"]
    if folder.is_dir() and not chosen:
        return {name: (folder / name).read_bytes() for name in names}
    version = chosen or toolbox.get("version")
    if not version:
        raise Problem(
            "The Toolbox is not where toolbox.toml in smia says. A Git "
            "address also needs a version line there."
        )
    source = str(folder) if (folder / ".git").exists() else toolbox["address"]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        folder = Path(temporary) / "toolbox"
        try:
            download(source, version, folder)
            files = {name: (folder / name).read_bytes() for name in names}
        except DownloadError as error:
            raise Problem(str(error)) from None
        except FileNotFoundError as error:
            missing = Path(error.filename).relative_to(folder).as_posix()
            raise Problem(f"Version {version} of the Toolbox has no {missing}.") from None
    if chosen:
        print(f"Formatting rules: {version}", flush=True)
    return files


def apps_in_use(repository: Path, settings: dict) -> list[str]:
    """Return where each program in the apps setting gets the file with its look."""
    names = settings.get("apps", [])
    if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
        raise Problem(f'apps in {SETTINGS} must be a list of Python parts, like ["my_program"].')
    files = []
    for name in names:
        part = repository / "python" / name.removeprefix("python/")
        packages = [path.parent for path in part.glob("src/*/__init__.py")]
        if len(packages) != 1:
            raise Problem(
                f"apps in {SETTINGS} names {name}, so python/{part.name}/src must have one folder "
                f"with an __init__.py. It has {len(packages) or 'none'}."
            )
        files.append((packages[0] / LOOK.name).relative_to(repository).as_posix())
    return files


def rules_in_use(repository: Path, record: dict[str, str]) -> dict[str, str]:
    """Return the formatting rules that parts were given, with their place in the Toolbox."""
    return {
        name: RULES[name.split("/")[0]][1]
        for name in record
        if name.split("/")[0] in RULES
        and Path(name).name == Path(RULES[name.split("/")[0]][1]).name
        and (repository / name).parent.is_dir()
    }


def style_as_tex(style: dict) -> str:
    """Write the style's values as LaTeX definitions."""
    organisation = {
        key: text.translate(LATEX_SPECIAL) for key, text in style["organisation"].items()
    }
    lines = ["% Made by smia from the style's settings file. Change it there, then reload."]
    lines += [
        f"\\definecolor{{{role}}}{{HTML}}{{{value}}}" for role, value in style["colors"].items()
    ]
    lines.append(f"\\orgname{{{organisation['name']}}}{{{organisation['affiliation']}}}")
    if "full" not in style["logos"]:
        lines.append("\\orglogo{}")
    if mark := watermark_of(style, "light"):
        lines.append(f"\\coverwatermark{{{mark[0]}}}{{{mark[1]}}}")
    if organisation["contact"]:
        lines.append(f"\\contactinfo{{Contact: {organisation['contact']}}}")
    lines += [f"\\trymainfont{{{font}}}" for font in style["font"]["main"]]
    return "\n".join(lines) + "\n"


def background_of(style: dict) -> str | None:
    """Return the background's file name in a project, or None if the style has none."""
    source = style.get("background", {}).get("image")
    return f"background{Path(source).suffix.lower()}" if source else None


def logo_files(style: dict) -> dict[str, str]:
    """Return the style's logos, and the name each one has in a project."""
    return {name: f"logo-{name.replace('_', '-')}.png" for name in style["logos"]}


def watermark_of(style: dict, page: str) -> tuple[str, float] | None:
    """Return the logo and the opacity of the watermark for light or dark pages."""
    marks = style.get("watermark", {})
    if page not in marks:
        return None
    opacity = marks[f"{page}_opacity"]
    if not isinstance(opacity, (int, float)) or not 0 <= opacity <= 1:
        raise Problem(f"{page}_opacity under [watermark] must be a number from 0 to 1.")
    for logo, file in logo_files(style).items():
        if style["logos"][logo] == marks[page]:
            return file, opacity
    raise Problem(f"The watermark {marks[page]} must also be one of the style's logos.")


def style_as_json(style: dict) -> str:
    """Write the style's values for programs. Logo paths start beside the file."""
    values = {
        "organisation": style["organisation"],
        "colors": {role: f"#{value}" for role, value in style["colors"].items()},
        "fonts": style["font"]["main"],
        "logos": logo_files(style),
        "app": app_style.for_programs(app_style.app_values(style)),
    }
    if style.get("colors_dark"):
        values["colors_dark"] = {role: f"#{value}" for role, value in style["colors_dark"].items()}
    if name := background_of(style):
        values["background"] = name
    for page in ("light", "dark"):
        if mark := watermark_of(style, page):
            values.setdefault("watermark", {})[page] = {"image": mark[0], "opacity": mark[1]}
    return json.dumps(values, indent=2, ensure_ascii=False) + "\n"


def style_as_css(style: dict) -> str:
    """Write the style's values as CSS variables for websites."""
    lines = [
        "/* Made by smia from the style's settings file. Change it there, then reload. */",
        ":root {",
    ]
    lines += [f"  --{role}: #{value};" for role, value in style["colors"].items()]
    if name := background_of(style):
        lines.append(f'  --background-image: url("{name}");')
    lines += watermark_as_css(style, "light")
    fonts = ", ".join(json.dumps(font, ensure_ascii=False) for font in style["font"]["main"])
    lines += [f"  --font-main: {fonts};", *app_style.as_css(app_style.app_values(style)), "}"]
    if style.get("colors_dark") or watermark_of(style, "dark"):
        lines += [
            "",
            '/* For dark pages: put class="dark" on the page, or on a part of it. */',
            ".dark {",
        ]
        lines += [f"  --{role}: #{value};" for role, value in style.get("colors_dark", {}).items()]
        lines += [*watermark_as_css(style, "dark"), "}"]
    return "\n".join(lines) + "\n"


def watermark_as_css(style: dict, page: str) -> list[str]:
    """Return the CSS variables of the watermark for light or dark pages."""
    if not (mark := watermark_of(style, page)):
        return []
    return [f'  --watermark-image: url("{mark[0]}");', f"  --watermark-opacity: {mark[1]};"]


def wanted_files(
    settings: dict, rules: dict[str, str] | None = None, apps: Sequence[str] = ()
) -> dict[str, bytes]:
    """Return the files that smia owns in a repository with these settings."""
    files = {
        f"{INSTALLED}/{name}": (BASE / "project" / name).read_bytes()
        for name in (
            "smia.cls",
            "add.py",
            "build.py",
            "check.py",
            "format.py",
            "update.py",
            "version.py",
            "changelog.py",
        )
    }
    style = style_files(settings)
    files |= {f"{INSTALLED}/{name}": content for name, content in style.items()}
    if apps:
        look = app_style.as_python(
            LOOK.read_text(encoding="utf-8"), json.loads(style["style.json"])["app"]
        )
        files |= {name: look.encode() for name in apps}
    unchecked = sorted(FOLDERS.get(kind, kind) for kind in KINDS if kind not in CHECKED)
    files[NOT_CHECKED] = (json.dumps(unchecked, indent=2) + "\n").encode()
    rules = rules or {}
    toolbox = toolbox_files(set(rules.values()), settings.get("toolbox_version"))
    files |= {name: toolbox[source] for name, source in rules.items()}
    if "license" in settings:
        files["LICENSE"] = license_text(settings)
    return {name: plain(name, content) for name, content in files.items()}


def license_text(settings: dict) -> bytes:
    """Return the chosen license with the year and the holder filled in."""
    chosen = settings["license"]
    if chosen not in LICENSES:
        raise Problem(f"There is no license '{chosen}'. Choose one of: {', '.join(LICENSES)}")
    text = (BASE / "licenses" / f"{chosen}.txt").read_text(encoding="utf-8")
    blank = "<year> <copyright holders>"
    if blank in text:
        missing = {"copyright_year", "copyright_holder"} - settings.keys()
        if missing:
            raise Problem(
                f"The license '{chosen}' needs {' and '.join(sorted(missing))} in {SETTINGS}."
            )
        text = text.replace(blank, f"{settings['copyright_year']} {settings['copyright_holder']}")
    return text.encode()


# --- Installing without losing changes ----------------------------------------


def plain(name: str, content: bytes) -> bytes:
    """Use one kind of line ending, because Git on Windows can change them."""
    return content if name.endswith(PICTURES) else content.replace(b"\r\n", b"\n")


def fingerprint(content: bytes) -> str:
    """Return a short value that changes when the content changes."""
    return hashlib.sha256(content).hexdigest()


def read_record(repository: Path) -> dict[str, str]:
    """Return the fingerprints of the files that smia wrote last time."""
    path = repository / RECORD
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def write_record(repository: Path, record: dict[str, str]) -> None:
    """Save the fingerprints of the files that smia wrote."""
    text = json.dumps(dict(sorted(record.items())), indent=2) + "\n"
    (repository / RECORD).write_bytes(text.encode())


def add_workflow(repository: Path, workflow: str = WORKFLOW) -> bool:
    """Add a GitHub workflow, unless there is one. WORKFLOW is only for versions.

    It is written once and then belongs to the repository, because a workflow
    on GitHub is not allowed to change workflow files.
    """
    path = repository / workflow
    if "GITHUB_ACTIONS" in os.environ:
        return False
    if path.exists() and fingerprint(plain(workflow, path.read_bytes())) not in OLD_CHECKS:
        return False
    if workflow == WORKFLOW and "smia_version" not in read_toml(repository / SETTINGS):
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(plain(workflow, (BASE / "repository" / path.name).read_bytes()))
    return True


def install(repository: Path, wanted: dict[str, bytes], replace_edited: bool = False) -> list[str]:
    """Write the files that smia owns, and return the names that changed.

    A file that was edited by hand stops everything before the first write.
    """
    record = read_record(repository)

    changed, edited = [], []
    for name in sorted(wanted.keys() | record.keys()):
        path = repository / name
        current = plain(name, path.read_bytes()) if path.exists() else None
        if current == wanted.get(name):
            continue
        changed.append(name)
        if current is not None and fingerprint(current) != record.get(name):
            edited.append(name)

    if edited and not replace_edited:
        raise Problem(conflict_message(repository, edited, wanted))
    unsaved = [name for name in edited if not is_committed(repository, name)]
    if unsaved:
        raise Problem(f"Commit these first, so your version is kept in Git: {', '.join(unsaved)}")

    for name in changed:
        if name in wanted:
            (repository / name).parent.mkdir(exist_ok=True)
            (repository / name).write_bytes(wanted[name])
        else:
            (repository / name).unlink()
    new_record = {name: fingerprint(content) for name, content in sorted(wanted.items())}
    if new_record != record:
        write_record(repository, new_record)
    return changed


def conflict_message(repository: Path, edited: list[str], wanted: dict[str, bytes]) -> str:
    """Show how each edited file differs from the version in smia."""
    parts = ["These files were edited in the repository, and smia has another version:"]
    for name in edited:
        parts.append(f"\n  {name}")
        if name.endswith(PICTURES):
            parts.append("  (a picture, so the difference can't be shown)")
            continue
        yours = (repository / name).read_text(encoding="utf-8", errors="replace").splitlines()
        theirs = wanted.get(name, b"").decode().splitlines()
        parts += difflib.unified_diff(yours, theirs, "yours", "smia", lineterm="", n=1)
    parts.append(
        "\nNothing was changed. Move your edit into smia or into the document. Then commit,"
        "\nand run the same command with --replace-edited to use smia's version."
    )
    return "\n".join(parts)


# --- Commands ----------------------------------------------------------------


def write_settings(repository: Path, settings: dict) -> None:
    """Write the settings file. JSON strings and numbers are also valid TOML."""
    lines = [f"{key} = {json.dumps(value, ensure_ascii=False)}" for key, value in settings.items()]
    (repository / SETTINGS).write_bytes(("\n".join(lines) + "\n").encode())


def where_from(style: dict[str, str]) -> dict[str, str]:
    """Return where this smia is, and the versions to use if it and the style have one.

    A style without versions is only on this computer, so a project that uses it
    has to use the smia that is here too.
    """
    try:
        version = newest_tag(BASE, "--points-at", "HEAD")
        if version and "style_version" in style and not git(BASE, "status", "--porcelain"):
            found = {"smia": git(BASE, "remote", "get-url", "origin"), "smia_version": version}
            rules = newest_version(read_toml(BASE / "toolbox.toml")["address"])
            return found | ({"toolbox_version": rules} if rules else {})
    except Problem:
        pass
    return {"smia": BASE.as_posix()}


def new(options: argparse.Namespace) -> None:
    """Create a small repository. Use add to put parts in it."""
    repository = options.repository.resolve()
    if repository.is_relative_to(BASE):
        raise Problem("Choose a place outside the smia folder, such as ../my_report.")
    if repository.exists() and (not repository.is_dir() or any(repository.iterdir())):
        raise Problem(f"{repository} already exists and is not empty.")
    try:
        holder = options.holder or git(BASE, "config", "user.name")
    except Problem:
        raise Problem('Add --holder "Your Name" for the license.') from None
    style = style_settings(options.style)
    settings = style | {
        "visibility": options.visibility,
        "license": options.license,
        "copyright_holder": holder,
        "copyright_year": date.today().year,
    }
    settings |= where_from(style)
    wanted = wanted_files(settings)  # Finds mistakes before anything is created.

    repository.mkdir(parents=True, exist_ok=True)
    git(repository, "init", "--initial-branch=main")
    write_settings(repository, settings)
    title = repository.name.replace("_", " ").replace("-", " ").capitalize()
    for name, content in read_template(BASE / "repository", {"@TITLE@": title}).items():
        if not name.endswith(".yml"):
            (repository / name).write_bytes(content)
    install(repository, wanted)
    add_workflow(repository)
    add_workflow(repository, CHECK)
    add_versions(repository)
    print(
        f"Created {repository}. Nothing is committed yet.\n\nAdd the first part, "
        f'for example:\n  cd "{repository}"\n  uv run .smia/add.py python my_program'
    )
    if "smia_version" not in settings:
        print(
            "\nIt follows the smia folder on this computer, because smia here or the style "
            "has no version. See README.md there for "
            "following versions on GitHub."
        )


def add_versions(repository: Path) -> list[str]:
    """Give the project and each part a version, unless it has one. Return the new files."""
    # A part of any other kind got its version from add. A folder with such a common name,
    # like web or media, can also be the project's own, so it is left alone.
    folders = [
        folder
        for kind in SUPPORTED
        for folder in sorted((repository / FOLDERS.get(kind, kind)).glob("*/"))
        if folder.name != "build" and not folder.name.startswith(".") and any(folder.iterdir())
    ]
    added = []
    for folder in (repository, *folders):
        if read_version(folder):
            continue
        # An old repository may already have versions, as tags.
        tag = newest_version(str(repository)) if folder == repository else None
        version = tag[1:] if tag else FIRST
        (folder / "VERSION").write_bytes(f"{version}\n".encode())
        added.append((folder / "VERSION").relative_to(repository).as_posix())
    tell_git(repository, added)
    return added


def tell_git(repository: Path, names: list[str]) -> None:
    """Make Git know new files. The update workflow commits only the files it knows."""
    if names and "GITHUB_ACTIONS" in os.environ:
        git(repository, "add", "--intent-to-add", "--force", "--", *names)


def read_template(folder: Path, values: dict[str, str]) -> dict[str, bytes]:
    """Read a folder of files, with the values filled in in their names and text."""
    files = {}
    for path in sorted(path for path in folder.rglob("*") if path.is_file()):
        name, text = path.relative_to(folder).as_posix(), path.read_text(encoding="utf-8")
        for blank, value in values.items():
            name = name.replace(blank, value)
            text = text.replace(
                blank,
                value.translate(LATEX_SPECIAL)
                if path.suffix == ".tex" and blank == "@TITLE@"
                else value,
            )
        files[name] = text.encode()
    return files


def part_name(kind: str, wish: str) -> str:
    """Return the name with lowercase letters, digits and underscores, or say what is wrong."""
    name = re.sub(r"[\s-]+", "_", wish.strip()).lower()
    if not re.fullmatch("[a-z][a-z0-9_]*", name):
        raise Problem(
            f"'{wish}' can't be used as a name. Start with a letter, and use only "
            "a to z, digits and underscores."
        )
    taken = name in TAKEN_NAMES or re.fullmatch("(com|lpt)[0-9]", name)
    if kind == "python":
        taken = taken or keyword.iskeyword(name) or name in sys.stdlib_module_names
    if taken:
        raise Problem(f"The name '{name}' already means something to the tools. Choose another.")
    return name


def add(options: argparse.Namespace) -> None:
    """Add a part, such as a program or a report, in a folder of its own."""
    repository, kind = options.repository.resolve(), options.kind
    if not (repository / SETTINGS).is_file():
        raise Problem(f"{repository} has no {SETTINGS}. Use adopt for an old repository.")
    name = part_name(kind, options.name)
    is_common = name == "common"
    template = BASE / "parts" / kind / ("common" if is_common else "part")
    if not template.is_dir() and (is_common or kind not in SHIMS):
        raise Problem(f"There is no common part for {kind} yet.")
    part = f"{FOLDERS.get(kind, kind)}/{name}"
    if (repository / part).exists():
        raise Problem(f"{part} already exists. Nothing was changed.")
    if kind == "python":
        check_workspace(repository)
    if kind in SHIMS:
        check_shim_is_known(repository, kind)

    title = name.replace("_", " ").capitalize()
    values = {
        "@name@": name,
        "@dashed@": name.replace("_", "-"),
        "@GUARD@": name.upper(),
        "@TITLE@": title,
    }
    if kind in SHIMS:
        definition = read_toml(BASE / "kinds" / f"{kind}.toml")
        contents, text = shim_files(definition, title), shim_steps(definition)
    else:
        steps = BASE / "parts" / kind / ("common_steps.txt" if is_common else "next_steps.txt")
        contents, text = read_template(template, values), steps.read_text(encoding="utf-8")
    files = {f"{part}/{path}": content for path, content in contents.items()}
    shared = read_template(BASE / "parts" / kind / "shared", values)
    files |= {path: content for path, content in shared.items() if not (repository / path).exists()}
    record = read_record(repository)
    if kind in RULES:
        rules, source = (text.replace("@name@", name) for text in RULES[kind])
        if not (repository / rules).exists():
            chosen = read_toml(repository / SETTINGS).get("toolbox_version")
            files[rules] = plain(rules, toolbox_files({source}, chosen)[source])
            record[rules] = fingerprint(files[rules])
        elif rules not in record:
            print(f"Kept your own {rules}.")

    for path, content in files.items():
        (repository / path).parent.mkdir(parents=True, exist_ok=True)
        (repository / path).write_bytes(content)
    write_record(repository, record)
    if not read_version(repository / part):
        (repository / part / "VERSION").write_bytes(f"{FIRST}\n".encode())
    if name != options.name:
        print(f"Used the name {name}, which works everywhere.")
    for blank, value in values.items():
        text = text.replace(blank, value)
    print(f"Added {part}.\n\n{text}", end="")


def check_shim_is_known(repository: Path, kind: str) -> None:
    """Stop if smia check in this repository would not say that the part is unchecked."""
    known = repository / NOT_CHECKED
    if not known.is_file() or kind not in json.loads(known.read_text(encoding="utf-8")):
        raise Problem(f"This project doesn't know the kind {kind} yet. Run this first: smia update")


def shim_steps(definition: dict) -> str:
    """Return what to do next, and say plainly what smia can't do."""
    start = f"{definition['start']}\n" if "start" in definition else ""
    return f"{start}NOT CHECKED: smia can't build or check {definition['title']} yet.\n"


def shim_files(definition: dict, title: str) -> dict[str, bytes]:
    """Return the files of a part from the definition of its kind."""
    folders = definition.get("folders", {})
    paragraphs = [
        f"# {title}",
        "Describe this part here: what it is and how to use it.",
        f"Open it with {definition['tool']}.",
    ]
    paragraphs += [definition[key] for key in ("start", "tip") if key in definition]
    if folders:
        rows = [f"| `{folder}` | {purpose} |" for folder, purpose in folders.items()]
        paragraphs.append("\n".join(["| Folder | Holds |", "| --- | --- |", *rows]))
    if "binary" in definition:
        paragraphs.append(
            "Git can't show or merge changes in these files, so only one person should change "
            "a file at a time. GitHub refuses files over 100 MB. For large files, set up "
            "[Git LFS](https://git-lfs.com) before you commit the first one."
        )
    paragraphs.append(
        f"**Not checked:** smia can't build or check {definition['title']} yet. "
        "`smia check` lists this part as not checked."
    )
    files = {"README.md": "\n\n".join(paragraphs) + "\n"}
    if "ignore" in definition:
        files[".gitignore"] = "\n".join(definition["ignore"]) + "\n"
    if "binary" in definition:
        # Some programs write the ending in capitals, and Git can tell the difference.
        endings = [form for ending in definition["binary"] for form in (ending, ending.upper())]
        files[".gitattributes"] = "".join(f"*.{ending} binary\n" for ending in endings)
    # Git leaves out empty folders.
    files |= {f"{folder}/.gitkeep": "" for folder in folders}
    return {path: text.encode() for path, text in files.items()}


def check_workspace(repository: Path) -> None:
    """Stop if the repository has a Python setup that would not find a new part."""
    path = repository / "pyproject.toml"
    if path.exists():
        workspace = read_toml(path).get("tool", {}).get("uv", {}).get("workspace", {})
        if "python/*" not in workspace.get("members", []):
            raise Problem(
                "This repository has its own pyproject.toml. Add this to it first:\n\n"
                '[tool.uv.workspace]\nmembers = ["python/*"]'
            )


def reload(options: argparse.Namespace) -> None:
    """Bring a repository up to date with its style."""
    repository = options.repository.resolve()
    if not (repository / SETTINGS).is_file():
        raise Problem(f"{repository} has no {SETTINGS}. Use adopt for an old repository.")
    extra = ["--replace-edited"] if options.replace_edited else []
    if "smia_version" in read_toml(repository / SETTINGS) and not options.from_this_folder:
        update = [sys.executable, str(BASE / "project" / "update.py"), str(repository), *extra]
        sys.exit(subprocess.run(update, check=False).returncode)
    settings = read_toml(repository / SETTINGS)
    apps = apps_in_use(repository, settings)
    wanted = wanted_files(settings, rules_in_use(repository, read_record(repository)), apps)
    changed = install(repository, wanted, options.replace_edited)
    tell_git(repository, [name for name in changed if name in apps])
    changed += [name for name in (WORKFLOW, CHECK) if add_workflow(repository, name)]
    changed += add_versions(repository)
    if not changed:
        print("Already up to date.")
        return
    print("Changed:", *changed, sep="\n  ")
    print("Build the documents and look at them before you commit. Page breaks can move.")


def adopt(options: argparse.Namespace) -> None:
    """Add the style to an old repository, on a branch of its own."""
    repository = options.repository.resolve()
    if not (repository / ".git").exists():
        raise Problem(f"{repository} is not the top folder of a Git repository.")
    if (repository / SETTINGS).exists() or (repository / INSTALLED).exists():
        raise Problem(f"{repository} already uses smia. Use reload.")
    if git(repository, "status", "--porcelain"):
        raise Problem("The repository has work that is not committed. Commit it first.")
    if git(repository, "branch", "--list", BRANCH):
        raise Problem(f"The branch {BRANCH} already exists. Rename or delete it first.")
    before = git(repository, "rev-parse", "--abbrev-ref", "HEAD")
    style = style_settings(options.style)
    settings = style | {"visibility": options.visibility} | where_from(style)
    wanted = wanted_files(settings)

    git(repository, "switch", "--create", BRANCH)
    write_settings(repository, settings)
    install(repository, wanted)
    added = [SETTINGS, INSTALLED]
    added += [name for name in (WORKFLOW, CHECK) if add_workflow(repository, name)]
    added += add_versions(repository)
    # An old ignore rule, such as *.png, must not leave a file out.
    git(repository, "add", "--force", "--", *added)
    git(repository, "commit", "--message", f"Add the {options.style} style")
    print(
        f"Added the style on the branch {BRANCH}. Your documents were not changed.\n"
        "README.md in smia shows how to move one document over.\n\n"
        f'To undo it:\n  cd "{repository}"\n  git switch {before}\n  git branch -D {BRANCH}'
    )


def main() -> None:
    """Read the command line and run one command."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(required=True, metavar="command")
    for command in (new, add, reload, adopt):
        summary = command.__doc__
        if command is add:
            summary += f" Only a folder so far, not built or checked: {', '.join(SHIMS)}."
        sub = commands.add_parser(command.__name__, help=command.__doc__, description=summary)
        sub.set_defaults(run=command)
        sub.add_argument("repository", type=Path, help="the repository's folder")
        if command is add:
            sub.add_argument("kind", choices=KINDS)
            sub.add_argument("name", help="such as assignment_1, or common for shared code")
        if command in (new, adopt):
            sub.add_argument("--style", required=True, choices=STYLES)
            sub.add_argument(
                "--visibility",
                default="private",
                choices=["private", "public"],
                help="who may see the repository (default: private)",
            )
        if command is new:
            sub.add_argument("--license", required=True, choices=LICENSES)
            sub.add_argument("--holder", help="who owns the copyright (default: your Git name)")
        if command is reload:
            sub.add_argument(
                "--replace-edited",
                action="store_true",
                help="use smia's version of files you edited and committed",
            )
            sub.add_argument(
                "--from-this-folder",
                action="store_true",
                help="use smia as it is here, not the version in smia.toml, "
                "to try a change before you give it a version",
            )
    options = parser.parse_args()
    try:
        options.run(options)
    except Problem as problem:
        sys.exit(str(problem))


if __name__ == "__main__":
    # Windows can otherwise fail on letters such as Ø when output goes to a file.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
