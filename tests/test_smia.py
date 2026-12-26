"""Tests for every command. Each test works on throwaway repositories."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1]
NEEDED = (
    "smia.py",
    "smia_command.py",
    "app_style.py",
    "apps",
    "styles.toml",
    "toolbox.toml",
    "project",
    "parts",
    "kinds",
    "licenses",
    "repository",
    ".gitignore",
)


def run(*command: object, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(part) for part in command],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def git(repository: Path, *arguments: str) -> str:
    result = run("git", *arguments, cwd=repository)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def commit_all(repository: Path) -> None:
    git(repository, "add", "--all")
    git(repository, "commit", "--message", "Save")


@pytest.fixture(autouse=True)
def not_on_github(monkeypatch):
    """Act as on a computer, also when GitHub runs the tests. smia looks at these names."""
    for name in [name for name in os.environ if name.startswith("GITHUB_")]:
        monkeypatch.delenv(name)


@pytest.fixture(autouse=True)
def git_identity(monkeypatch, tmp_path):
    settings = tmp_path / "gitconfig"
    settings.write_text("[user]\n\tname = Test Person\n\temail = test@example.com\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(settings))


@pytest.fixture
def base(tmp_path):
    """A copy of smia, so that a test can change a style."""
    copy = tmp_path / "the tool"
    for name in NEEDED:
        source, target = SOURCE / name, copy / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source, target) if source.is_dir() else shutil.copy(source, target)
    copy_repository("styles.toml", "test", copy / "styles/test")
    copy_repository("toolbox.toml", "address", copy / "toolbox")
    # The style can get new colours at any time, so the tests set the ones they look for.
    style = copy / "styles/test/style.toml"
    text = style.read_text(encoding="utf-8")
    for role, colour in (("primary", "1F4E79"), ("accent", "2E8B8B")):
        text = re.sub(f'^{role} = "[0-9A-F]+"', f'{role} = "{colour}"', text, flags=re.MULTILINE)
    style.write_text(text, encoding="utf-8")
    other = copy / "styles/other"
    shutil.copytree(copy / "styles/test", other)
    values = (other / "style.toml").read_text(encoding="utf-8").replace("Test style", "Other style")
    (other / "style.toml").write_text(values, encoding="utf-8")
    (copy / "styles.toml").write_text('test = "styles/test"\nother = "styles/other"\n')
    return copy


def copy_repository(settings: str, key: str, target: Path) -> None:
    """Get the test style or the Toolbox from its folder or its Git address."""
    address = tomllib.loads((SOURCE / settings).read_text(encoding="utf-8"))[key]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        folder = SOURCE / ("styles/test" if key == "test" else "toolbox")
        if not folder.is_dir():
            folder = Path(temporary) / "copy"
            git(SOURCE, "clone", "--depth=1", address, str(folder))
        shutil.copytree(folder, target, ignore=shutil.ignore_patterns(".git"))


@pytest.fixture
def smia(base):
    def call(*arguments: object) -> subprocess.CompletedProcess:
        return run(sys.executable, "smia.py", *arguments, cwd=base)

    return call


@pytest.fixture
def report(smia, tmp_path):
    """A new repository with everything committed."""
    repository = tmp_path / "my report"
    result = smia("new", repository, "--style", "test", "--license", "MIT")
    assert result.returncode == 0, result.stderr
    assert add(repository, "tex", "report").returncode == 0
    commit_all(repository)
    return repository


@pytest.fixture
def old(tmp_path):
    """An old repository that ignores pictures."""
    repository = tmp_path / "old"
    repository.mkdir()
    git(repository, "init", "--initial-branch=main")
    (repository / "old.tex").write_text("\\documentclass{article}\n")
    (repository / "LICENSE").write_text("Old license\n")
    (repository / ".gitignore").write_text("*.png\n")
    commit_all(repository)
    return repository


def add(repository: Path, kind: str, name: str) -> subprocess.CompletedProcess:
    return run(sys.executable, ".smia/add.py", kind, name, cwd=repository)


def change_colour(base: Path, colour: str = "123456") -> None:
    style = base / "styles/test/style.toml"
    style.write_text(style.read_text(encoding="utf-8").replace("1F4E79", colour), encoding="utf-8")


def style_of(repository: Path) -> str:
    return (repository / ".smia/smia-style.tex").read_text(encoding="utf-8")


def test_new_has_the_chosen_style_and_license(report):
    assert "Test style" in style_of(report)
    assert "Test Person" in (report / "LICENSE").read_text(encoding="utf-8")
    assert 'style = "test"' in (report / "smia.toml").read_text(encoding="utf-8")


def test_new_refuses_a_folder_with_files(smia, old):
    result = smia("new", old, "--style", "test", "--license", "MIT")
    assert result.returncode and "not empty" in result.stderr


def test_new_refuses_a_place_inside_smia(smia, base):
    result = smia("new", "inside", "--style", "test", "--license", "MIT")
    assert result.returncode and not (base / "inside").exists()


def test_reload_changes_only_the_style(smia, base, report):
    (report / "latex/report/report.tex").write_text("My unsaved text")
    change_colour(base)
    result = smia("reload", report)
    assert result.returncode == 0, result.stderr
    assert "123456" in style_of(report)
    assert (report / "latex/report/report.tex").read_text() == "My unsaved text"
    changed = {line.split()[-1] for line in git(report, "status", "--porcelain").splitlines()}
    assert changed == {
        "latex/report/report.tex",
        ".smia/smia-style.tex",
        ".smia/style.css",
        ".smia/style.json",
        ".smia/installed.json",
    }
    assert "Already up to date" in smia("reload", report).stdout


def test_programs_and_websites_get_the_same_values(smia, base, report):
    change_colour(base)
    assert smia("reload", report).returncode == 0
    values = json.loads((report / ".smia/style.json").read_text(encoding="utf-8"))
    css = (report / ".smia/style.css").read_text(encoding="utf-8")
    assert values["colors"]["primary"] == "#123456"
    assert "--primary: #123456;" in css
    assert '--font-main: "Arial", "Liberation Sans";' in css
    for role, value in values["colors"].items():
        assert f"{{{role}}}{{HTML}}{{{value[1:]}}}" in style_of(report)
        assert f"--{role}: {value};" in css
    assert all((report / ".smia" / logo).is_file() for logo in values["logos"].values())


def test_a_background_picture_comes_and_goes_with_the_style(smia, base, report):
    style = base / "styles/test"
    settings = (style / "style.toml").read_text(encoding="utf-8")
    with_picture = settings + '\n[background]\nimage = "map.jpg"\n'
    (style / "style.toml").write_text(with_picture, encoding="utf-8")
    assert "has no file map.jpg" in smia("reload", report).stderr
    (style / "map.jpg").write_bytes(b"a picture")
    assert smia("reload", report).returncode == 0
    assert (report / ".smia/background.jpg").read_bytes() == b"a picture"
    assert 'url("background.jpg")' in (report / ".smia/style.css").read_text(encoding="utf-8")
    (style / "style.toml").write_text(settings, encoding="utf-8")
    assert smia("reload", report).returncode == 0
    assert not (report / ".smia/background.jpg").exists()


def test_a_style_can_have_dark_colours_and_more_logos(smia, base, report):
    style = base / "styles/test"
    text = (style / "style.toml").read_text(encoding="utf-8")
    text = text.replace("[logos]", '[logos]\nsymbol_black = "black.png"')
    text = text.replace('contact = "nobody@example.com"', 'contact = ""')
    text += '\n[colors_dark]\npage = "001122"\n'
    (style / "style.toml").write_text(text, encoding="utf-8")
    (style / "black.png").write_bytes(b"a\r\npicture")
    (style / "logo-symbol.svg").write_text("<svg/>")
    assert smia("reload", report).returncode == 0
    files = report / ".smia"
    values = json.loads((files / "style.json").read_text(encoding="utf-8"))
    assert values["colors_dark"] == {"page": "#001122"}
    assert (files / values["logos"]["symbol_black"]).read_bytes() == b"a\r\npicture"
    assert (files / "logo-symbol.svg").is_file()
    assert ".dark {\n  --page: #001122;\n}" in (files / "style.css").read_text(encoding="utf-8")
    assert "contactinfo" not in style_of(report)


def test_a_style_can_have_a_watermark_instead_of_a_large_logo(smia, base, report):
    style = base / "styles/test"
    before = (style / "style.toml").read_text(encoding="utf-8")
    text = before.replace('full = "logo-full.png"\n', "")
    marks = '\n[watermark]\nlight = "{}"\nlight_opacity = {}\n'
    for picture, opacity, message in (
        ("other.png", 0.1, "must also be one of the style's logos"),
        ("logo-symbol.png", 6, "from 0 to 1"),
    ):
        (style / "style.toml").write_text(text + marks.format(picture, opacity), encoding="utf-8")
        assert message in smia("reload", report).stderr
    (style / "style.toml").write_text(text + marks.format("logo-symbol.png", 0.1), encoding="utf-8")
    result = smia("reload", report)
    assert result.returncode == 0, result.stderr
    assert not (report / ".smia/logo-full.png").exists()
    values = json.loads((report / ".smia/style.json").read_text(encoding="utf-8"))
    assert values["watermark"] == {"light": {"image": "logo-symbol.png", "opacity": 0.1}}
    assert "--watermark-opacity: 0.1;" in (report / ".smia/style.css").read_text(encoding="utf-8")
    assert "\\coverwatermark{logo-symbol.png}{0.1}" in style_of(report)
    if shutil.which("xelatex"):
        built = run(sys.executable, ".smia/build.py", cwd=report)
        assert built.returncode == 0, built.stdout + built.stderr


def test_a_style_copy_beside_smia_is_used_before_its_address(smia, base, report):
    (base / "styles.toml").write_text('test = "https://example.com/style.git"\n')
    (base / "toolbox.toml").write_text('address = "https://example.com/toolbox.git"\n')
    change_colour(base)
    result = smia("reload", report)
    assert result.returncode == 0, result.stderr
    assert "123456" in style_of(report)
    assert add(report, "python", "tool").returncode == 0


def test_a_wrong_colour_changes_nothing(smia, base, report):
    change_colour(base, "green")
    result = smia("reload", report)
    assert result.returncode and "colour primary" in result.stderr
    assert git(report, "status", "--porcelain") == ""


def test_reload_switches_style_and_license(smia, report):
    settings = report / "smia.toml"
    text = settings.read_text(encoding="utf-8")
    settings.write_text(
        text.replace("test", "other").replace("MIT", "Apache-2.0"), encoding="utf-8"
    )
    result = smia("reload", report)
    assert result.returncode == 0
    assert "Other style" in style_of(report)
    assert "Apache License" in (report / "LICENSE").read_text(encoding="utf-8")


def test_reload_shows_a_conflict_and_writes_nothing(smia, base, report):
    style = report / ".smia/smia-style.tex"
    style.write_text(style_of(report).replace("2E8B8B", "ABCDEF"), encoding="utf-8")
    (base / "project/smia.cls").write_text("% new class\n")
    change_colour(base)
    before = git(report, "diff")
    result = smia("reload", report)
    assert result.returncode
    assert "-\\definecolor{accent}{HTML}{ABCDEF}" in result.stderr
    assert "+\\definecolor{accent}{HTML}{2E8B8B}" in result.stderr
    assert git(report, "diff") == before


def test_replace_edited_needs_the_edit_to_be_committed(smia, base, report):
    style = report / ".smia/smia-style.tex"
    style.write_text(style_of(report) + "% mine\n", encoding="utf-8")
    result = smia("reload", report, "--replace-edited")
    assert result.returncode and "Commit these first" in result.stderr
    assert "% mine" in style_of(report)
    commit_all(report)
    assert smia("reload", report, "--replace-edited").returncode == 0
    assert "% mine" not in style_of(report)


def test_windows_line_endings_are_not_an_edit(smia, base, report):
    for name in (".smia/smia-style.tex", ".smia/smia.cls", "LICENSE"):
        path = report / name
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    change_colour(base)
    result = smia("reload", report)
    assert result.returncode == 0, result.stderr


def test_adopt_leaves_documents_and_the_old_branch_alone(smia, old):
    before = git(old, "rev-parse", "main")
    result = smia("adopt", old, "--style", "test")
    assert result.returncode == 0, result.stderr
    assert git(old, "branch", "--show-current") == "smia-style"
    assert git(old, "rev-parse", "main") == before
    assert git(old, "status", "--porcelain") == ""
    changes = git(old, "diff", "--name-status", "main").splitlines()
    assert {line.split("\t")[1] for line in changes} == {
        "smia.toml",
        "VERSION",
        ".github/workflows/check.yml",
        ".smia/add.py",
        ".smia/build.py",
        ".smia/changelog.py",
        ".smia/check.py",
        ".smia/format.py",
        ".smia/update.py",
        ".smia/version.py",
        ".smia/style.css",
        ".smia/style.json",
        ".smia/not_checked.json",
        ".smia/installed.json",
        ".smia/logo-full.png",
        ".smia/logo-symbol.png",
        ".smia/smia-style.tex",
        ".smia/smia.cls",
    }
    assert all(line.startswith("A") for line in changes)


@pytest.mark.parametrize("name", ["old.tex", "new_file.txt"])
def test_adopt_refuses_uncommitted_work(smia, old, name):
    (old / name).write_text("unsaved")
    result = smia("adopt", old, "--style", "test")
    assert result.returncode and "not committed" in result.stderr
    assert git(old, "branch", "--show-current") == "main"
    assert (old / name).read_text() == "unsaved"


def test_an_old_license_is_not_overwritten(smia, old):
    smia("adopt", old, "--style", "test")
    settings = old / "smia.toml"
    settings.write_text(settings.read_text() + 'license = "GPL-3.0-only"\n')
    result = smia("reload", old)
    assert result.returncode and "LICENSE" in result.stderr
    assert (old / "LICENSE").read_text() == "Old license\n"


@pytest.fixture
def released(base, tmp_path):
    """smia and two styles, each in a Git repository that stands in for GitHub."""
    addresses = [
        f'{name} = "{publish(base / "styles" / name, tmp_path / f"{name}.git")}"'
        for name in ("test", "other")
    ]
    (base / "styles.toml").write_text("\n".join(addresses), encoding="utf-8")
    address = publish(base / "toolbox", tmp_path / "toolbox.git")
    (base / "toolbox.toml").write_text(f'address = "{address}"\nversion = "v0.1.0"\n')
    publish(base, tmp_path / "smia.git")
    return base


def publish(folder: Path, remote: Path) -> str:
    """Give a folder a Git repository with version v0.1.0 and a remote."""
    git(folder, "init", "--bare", "--initial-branch=main", str(remote))
    git(folder, "init", "--initial-branch=main")
    git(folder, "remote", "add", "origin", remote.as_uri())
    release(folder, "v0.1.0")
    return remote.as_uri()


def release(folder: Path, version: str) -> None:
    commit_all(folder)
    git(folder, "tag", version)
    git(folder, "push", "origin", "main", version)


def change_setting(repository: Path, old_text: str, new_text: str) -> None:
    settings = repository / "smia.toml"
    text = settings.read_text(encoding="utf-8")
    assert old_text in text
    settings.write_text(text.replace(old_text, new_text), encoding="utf-8")


def update(repository: Path) -> subprocess.CompletedProcess:
    return run(sys.executable, ".smia/update.py", cwd=repository)


STYLE_LINE = 'style_version = "{}"'


def test_a_project_follows_its_style_version(released, smia, report, tmp_path):
    settings = (report / "smia.toml").read_text(encoding="utf-8")
    assert STYLE_LINE.format("v0.1.0") in settings
    assert 'smia_version = "v0.1.0"' in settings
    assert (report / ".github/workflows/update-style.yml").is_file()
    other = tmp_path / "other"
    smia("new", other, "--style", "other", "--license", "MIT")
    change_colour(released)
    release(released / "styles/test", "v0.2.0")

    assert "Already up to date" in update(report).stdout
    change_setting(report, STYLE_LINE.format("v0.1.0"), STYLE_LINE.format("v0.2.0"))
    result = update(report)
    assert result.returncode == 0, result.stderr
    assert "123456" in style_of(report)
    assert "Already up to date" in update(report).stdout
    assert "Already up to date" in update(other).stdout
    change_setting(report, STYLE_LINE.format("v0.2.0"), STYLE_LINE.format("v0.1.0"))
    assert smia("reload", report).returncode == 0
    assert "1F4E79" in style_of(report)


def test_the_layout_follows_the_smia_version(released, report):
    layout = released / "project/smia.cls"
    layout.write_text(layout.read_text(encoding="utf-8") + "% new\n", encoding="utf-8")
    release(released, "v0.2.0")
    assert "Already up to date" in update(report).stdout
    change_setting(report, 'smia_version = "v0.1.0"', 'smia_version = "v0.2.0"')
    assert update(report).returncode == 0
    assert (report / ".smia/smia.cls").read_text(encoding="utf-8").endswith("% new\n")


def test_a_style_can_move_without_changing_projects(released, report, tmp_path):
    moved = tmp_path / "moved.git"
    (tmp_path / "test.git").rename(moved)
    styles = released / "styles.toml"
    styles.write_text(
        styles.read_text(encoding="utf-8").replace("test.git", "moved.git"), encoding="utf-8"
    )
    assert "Could not get" in update(report).stderr
    commit_all(released)
    git(released, "push", "origin", "main")
    result = update(report)
    assert result.returncode == 0 and "Already up to date" in result.stdout, result.stderr


def test_a_style_without_versions_keeps_the_project_on_this_computer(released, smia, tmp_path):
    """A private style can be used before it is on GitHub, beside a smia from GitHub."""
    mine = released / "styles/mine"
    shutil.copytree(released / "styles/test", mine, ignore=shutil.ignore_patterns(".git"))
    styles = released / "styles.toml"
    text = styles.read_text(encoding="utf-8") + '\nmine = "https://example.com/mine.git"\n'
    styles.write_text(text, encoding="utf-8")
    release(released, "v0.2.0")
    project = tmp_path / "private"
    result = smia("new", project, "--style", "mine", "--license", "MIT")
    assert result.returncode == 0, result.stderr
    settings = tomllib.loads((project / "smia.toml").read_text(encoding="utf-8"))
    assert "smia_version" not in settings and settings["smia"] == released.as_posix()
    assert "Already up to date" in update(project).stdout


def test_a_style_folder_with_versions_works_without_github(base, smia, tmp_path):
    style = base / "styles/test"
    git(style, "init", "--initial-branch=main")
    commit_all(style)
    git(style, "tag", "v0.9.0")
    git(style, "tag", "v0.10.0")
    repository = tmp_path / "project"
    assert smia("new", repository, "--style", "test", "--license", "MIT").returncode == 0
    assert STYLE_LINE.format("v0.10.0") in (repository / "smia.toml").read_text(encoding="utf-8")
    change_colour(base)
    assert "Already up to date" in update(repository).stdout


def test_reload_can_try_a_change_in_smia_without_a_version(released, smia, report):
    (released / "project/smia.cls").write_text("% new\n")
    assert "Already up to date" in smia("reload", report).stdout
    assert smia("reload", report, "--from-this-folder").returncode == 0
    assert (report / ".smia/smia.cls").read_text() == "% new\n"


@pytest.mark.parametrize("line", ["style_version", "smia_version"])
@pytest.mark.parametrize(("version", "message"), [("v9", "Could not get"), ("main", "a branch")])
def test_update_refuses_what_is_not_a_version(released, report, line, version, message):
    change_setting(report, f'{line} = "v0.1.0"', f'{line} = "{version}"')
    before = git(report, "diff")
    result = update(report)
    assert result.returncode and message in result.stderr
    assert git(report, "diff") == before


def test_update_asks_for_a_missing_style_version(released, report):
    change_setting(report, STYLE_LINE.format("v0.1.0"), "")
    result = update(report)
    assert result.returncode and 'style_version = "v0.1.0"' in result.stderr


def test_update_stops_at_files_edited_by_hand(released, report):
    style = report / ".smia/smia-style.tex"
    style.write_text(style_of(report) + "% mine\n", encoding="utf-8")
    result = update(report)
    assert result.returncode and "edited in the repository" in result.stderr
    assert "% mine" in style_of(report)


def test_update_can_replace_a_committed_edit(released, report):
    style = report / ".smia/smia-style.tex"
    style.write_text(style_of(report) + "% mine\n", encoding="utf-8")
    commit_all(report)
    result = run(sys.executable, ".smia/update.py", "--replace-edited", cwd=report)
    assert result.returncode == 0, result.stderr
    assert "% mine" not in style_of(report)


def test_an_old_repository_starts_to_follow_versions(released, smia, old):
    result = smia("adopt", old, "--style", "test")
    assert result.returncode == 0, result.stderr
    assert ".github/workflows/update-style.yml" in git(old, "ls-files")
    assert STYLE_LINE.format("v0.1.0") in (old / "smia.toml").read_text(encoding="utf-8")


def test_the_token_goes_to_github_only(monkeypatch):
    monkeypatch.syspath_prepend(str(SOURCE))
    from smia import git_environment

    monkeypatch.setenv("STYLE_TOKEN", "secret")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "0")
    assert git_environment("https://github.com/someone/style.git")["GIT_CONFIG_COUNT"] == "1"
    for other in ("https://github.com.example.com/x", "https://example.com/x"):
        environment = git_environment(other)
        assert environment["GIT_CONFIG_COUNT"] == "0" and "STYLE_TOKEN" not in environment


def test_a_missing_token_is_explained_on_github(released, report, monkeypatch, tmp_path):
    (tmp_path / "test.git").rename(tmp_path / "hidden.git")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("STYLE_TOKEN", "")
    result = update(report)
    assert result.returncode and "secret named STYLE_TOKEN" in result.stderr


def test_a_public_repository_with_a_private_style_gets_a_warning(
    smia, base, report, tmp_path, monkeypatch
):
    settings = base / "styles/other/style.toml"
    settings.write_text("private = true\n" + settings.read_text(encoding="utf-8"), encoding="utf-8")

    def create(name: str, style: str, visibility: str) -> str:
        result = smia(
            "new", tmp_path / name, "--style", style, "--license", "MIT", "--visibility", visibility
        )
        assert result.returncode == 0, result.stderr
        return result.stdout

    assert "WARNING" in create("a", "other", "public")
    assert "WARNING" not in create("b", "other", "private")
    assert "WARNING" not in create("c", "test", "public")
    monkeypatch.setenv("REPOSITORY_IS_PRIVATE", "false")
    assert "WARNING" in update(tmp_path / "b").stdout


def test_a_repository_sets_itself_up_from_its_settings(base, report):
    """Without versions, the smia folder on the computer is used."""
    change_setting(report, 'style = "test"', 'style = "other"')
    change_setting(report, 'license = "MIT"', 'license = "Apache-2.0"')
    (report / ".smia/smia.cls").unlink()
    (report / "LICENSE").unlink()
    result = update(report)
    assert result.returncode == 0, result.stderr
    assert "Other style" in style_of(report)
    assert (report / ".smia/smia.cls").is_file()
    assert "Apache License" in (report / "LICENSE").read_text(encoding="utf-8")
    before = git(report, "status", "--porcelain"), git(report, "diff")
    assert "Already up to date" in update(report).stdout
    assert (git(report, "status", "--porcelain"), git(report, "diff")) == before


def test_update_says_when_the_folder_is_gone(base, report):
    shutil.move(base, base.with_name("moved"))
    result = update(report)
    assert result.returncode and "smia is not in" in result.stderr


@pytest.mark.skipif(shutil.which("xelatex") is None, reason="XeLaTeX is not installed")
def test_the_report_builds_from_any_folder(smia, tmp_path):
    repository = tmp_path / "Røer report"
    smia("new", repository, "--style", "test", "--license", "MIT")
    add(repository, "tex", "report")
    (repository / "deeper").mkdir()
    shutil.move(repository / "latex/report", repository / "deeper/report")
    result = run(sys.executable, ".smia/build.py", cwd=repository)
    assert result.returncode == 0, result.stdout + result.stderr
    assert (repository / "deeper/report/build/report.pdf").stat().st_size > 10_000
    assert "build" not in git(repository, "status", "--porcelain", "--untracked-files=all").replace(
        ".smia/build.py", ""
    )
    log = (repository / "deeper/report/build/report.log").read_text(errors="replace")
    assert "undefined references" not in log and "Rerun to get" not in log


def test_a_new_repository_is_small(smia, tmp_path):
    repository = tmp_path / "small"
    smia("new", repository, "--style", "test", "--license", "MIT")
    assert {path.name for path in repository.iterdir()} == {
        ".git",
        ".github",
        ".gitignore",
        ".smia",
        "LICENSE",
        "README.md",
        "VERSION",
        "smia.toml",
    }
    assert "nothing" not in run(sys.executable, ".smia/build.py", "--list", cwd=repository).stdout


@pytest.fixture
def course(report):
    """The example course: four Python assignments, one in C, and the report."""
    for number in range(1, 5):
        assert add(report, "python", f"assignment_{number}").returncode == 0
    result = add(report, "c", "extra")
    assert result.returncode == 0, result.stderr
    commit_all(report)
    return report


def uv(repository: Path, *arguments: str) -> subprocess.CompletedProcess:
    return run("uv", *arguments, cwd=repository)


def test_the_course_has_a_folder_for_each_part(course):
    assert {path.name for path in (course / "python").iterdir() if path.is_dir()} == {
        "assignment_1",
        "assignment_2",
        "assignment_3",
        "assignment_4",
    }
    for name in ("src/assignment_1/__init__.py", "src/assignment_1/main.py", "tests/test_main.py"):
        assert (course / "python/assignment_1" / name).is_file()
    assert (course / "latex/report/report.tex").is_file()
    assert not [path for path in course.rglob("*") if "@" in path.name]


def test_python_parts_run_and_share_code(course):
    assert add(course, "python", "common").returncode == 0
    result = uv(course, "add", "--package", "assignment-1", "common")
    assert result.returncode == 0, result.stderr
    result = uv(course, "run", "--package", "assignment-4", "assignment_4")
    assert result.stdout == "Hello from assignment_4\n", result.stderr
    result = uv(course, "run", "--all-packages", "pytest", "-q")
    assert "9 passed" in result.stdout, result.stdout + result.stderr


@pytest.mark.skipif(shutil.which("cmake") is None, reason="CMake is not installed")
def test_c_parts_build_and_share_code(course):
    add(course, "c", "common")
    code = course / "c/extra/src/extra.c"
    code.write_text(
        '#include "common.h"\n'
        + code.read_text().replace("return first + second", "return common_add(first, second)")
    )
    result = run("cmake", "--workflow", "--preset", "check", cwd=course / "c")
    assert "100% tests passed" in result.stdout, result.stdout + result.stderr


def check(repository: Path, *arguments: str, **environment: str) -> tuple[int, str]:
    """Run the check. The variables from GitHub are left out unless they are given."""
    own = {key: value for key, value in os.environ.items() if not key.startswith("GITHUB_")}
    result = subprocess.run(
        [sys.executable, ".smia/check.py", *arguments],
        cwd=repository,
        env=own | environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return result.returncode, result.stdout + result.stderr


@pytest.fixture
def program(report):
    """A repository with one Python part, on the branch dev. It needs no LaTeX to check."""
    shutil.rmtree(report / "latex")
    assert add(report, "stm32", "motor").returncode == 0  # Nothing checks this kind.
    assert add(report, "python", "tool").returncode == 0
    commit_all(report)
    git(report, "switch", "--create", "dev")
    return report


def finish_texts(repository: Path) -> None:
    """Replace the example texts, as the owner would."""
    part = repository / "python/tool"
    for file in (
        repository / "README.md",
        part / "README.md",
        part / "pyproject.toml",
        part / "src/tool/__init__.py",
    ):
        text = file.read_text(encoding="utf-8").replace("Describe tool in one sentence", "A tool")
        text = text.replace("Describe this p", "This is a p")
        file.write_text(text, encoding="utf-8")


UNTESTED = "\n\ndef unused(value):\n    a = value\n    b = a\n    c = b\n    return c\n"


def test_a_new_python_part_is_good_enough_for_dev_but_not_main(program):
    assert (program / ".github/workflows/check.yml").is_file()
    code, text = check(program)
    assert code == 0 and "Passed for dev" in text, text
    assert "NOT CHECKED, because smia can't check them so far: stm32/motor" in text
    assert "Passed for dev, apart from what was not checked" in text
    code, text = check(program, "--level", "main")
    assert code and "still has its example text" in text
    finish_texts(program)
    code, text = check(program, "--level", "main")
    assert code == 0 and "Passed for main" in text, text
    assert not git(program, "status", "--porcelain", "--untracked-files=all", "*.coverage*")


def test_the_check_is_as_strict_as_the_branch(program):
    finish_texts(program)
    main = program / "python/tool/src/tool/main.py"
    start, end = main.read_text().split("\n\nif __name__")
    main.write_text(f"{start.rstrip()}\n{UNTESTED}\n\nif __name__{end}")
    code, text = check(program)
    assert code == 0 and "80% is needed" in text and "main.py: lines 15-18" in text, text
    assert "descriptions" not in text
    assert "WARNING: 1 to fix before this can go to main" in text and "FAILED" not in text
    git(program, "switch", "--create", "try_something")
    code, text = check(program)
    assert code == 0 and "Nothing is required on the branch 'try_something'" in text
    assert "80% is needed" in text
    code, text = check(program, GITHUB_ACTIONS="true", GITHUB_BASE_REF="main")
    assert code and "90% is needed" in text and "main.py:14: Missing docstring" in text, text
    code, text = check(program, GITHUB_ACTIONS="true", GITHUB_REF_NAME="dev")
    assert code == 0 and "Checking as dev" in text and "::warning title=1 to fix::" in text


def test_the_coverage_limits_can_be_changed(program):
    settings = program / "smia.toml"
    text = settings.read_text(encoding="utf-8")
    main = program / "python/tool/src/tool/main.py"
    main.write_text(main.read_text() + UNTESTED)
    assert "80% is needed" in check(program)[1]
    settings.write_text(text + "\n[check]\ncoverage_dev = 40\n", encoding="utf-8")
    assert "Passed for dev" in check(program)[1]
    assert "Already up to date" in update(program).stdout
    settings.write_text(text + '\n[check]\ncoverage_dev = "much"\n', encoding="utf-8")
    assert "must be numbers from 0 to 100" in check(program)[1]


def test_the_check_shows_failing_and_missing_tests(program):
    tests = program / "python/tool/tests/test_main.py"
    tests.write_text("def test_sum():\n    assert 1 + 1 == 3\n")
    code, text = check(program, "--level", "main")
    assert code and "the tests failed" in text and "assert (1 + 1) == 3" in text
    tests.write_text("def test_nothing():\n    pass\n")
    code, text = check(program, "--level", "main")
    assert code and "0% is covered" in text, text
    tests.unlink()
    code, text = check(program, "--level", "main")
    assert code and "there are no tests" in text


@pytest.fixture
def c_program(program):
    """The program, with a C part instead of the Python part."""
    shutil.rmtree(program / "python")
    assert add(program, "c", "motor").returncode == 0
    return program


needs_cmake = pytest.mark.skipif(shutil.which("cmake") is None, reason="CMake is not installed")
needs_coverage = pytest.mark.skipif(
    shutil.which("cmake") is None or sys.platform == "win32",
    reason="there is no CMake, or its compiler may not measure coverage",
)


@needs_cmake
def test_c_parts_are_built_and_tested(c_program):
    code, text = check(c_program)
    assert code == 0 and "c/motor\n  tests passed" in text and "Passed for dev" in text, text
    assert "c/motor" not in text.partition("NOT CHECKED, because")[2]
    assert not (c_program / "c/build").exists()
    code, text = check(c_program, "--level", "main")
    assert code and "README.md still has its example text" in text, text
    test = c_program / "c/motor/tests/test_motor.c"
    working = test.read_text()
    test.write_text(working.replace("== 5", "== 6"))
    code, text = check(c_program, "--level", "main")
    assert code and "the tests failed" in text and "FAILED: 2 + 3 is 5" in text, text
    test.write_text("this is not C\n")
    code, text = check(c_program, "--level", "main")
    assert code and "the C parts do not build" in text and "test_motor.c" in text, text
    test.write_text(working)
    rules = c_program / "c/motor/CMakeLists.txt"
    lines = [line for line in rules.read_text().splitlines() if not line.startswith("add_test")]
    rules.write_text("\n".join(lines) + "\n")
    code, text = check(c_program, "--level", "main")
    assert code and "there are no tests" in text, text


@needs_coverage
def test_c_coverage_counts_only_the_tests_of_the_part(c_program):
    assert "tests passed, 100% covered" in check(c_program)[1]  # main is left out.
    # The tests of motor use all of common, and the tests of common use half of it.
    assert add(c_program, "c", "common").returncode == 0
    common, motor = (c_program / f"c/{name}/src/{name}.c" for name in ("common", "motor"))
    common.write_text(
        common.read_text() + "\nint common_twice(int value)\n{\n    return 2 * value;\n}\n"
    )
    header = c_program / "c/common/include/common.h"
    header.write_text(header.read_text().replace("#endif", "int common_twice(int);\n#endif"))
    motor.write_text(
        '#include "common.h"\n'
        + motor.read_text().replace("first + second", "common_twice(first) - first + second")
    )
    (c_program / "c/motor/src/forgotten.c").write_text("int forgotten;\n")
    code, text = check(c_program, "--level", "main")
    assert code and "50% is covered by tests, and 90% is needed" in text, text
    assert "c/common/src/common.c: lines 8, 10" in text, text
    assert "c/motor\n  tests passed, 100% covered" in text, text
    assert "c/motor/src/forgotten.c is not in c/motor/CMakeLists.txt" in text, text


@pytest.mark.skipif(sys.platform == "win32", reason="links need more rights on Windows")
def test_a_check_that_lacks_its_tool_does_not_pass(report, tmp_path, monkeypatch):
    add(report, "c", "motor")
    tools = tmp_path / "tools"
    tools.mkdir()
    for name in ("git", "uv", "uvx"):
        (tools / name).symlink_to(shutil.which(name))
    monkeypatch.setenv("PATH", str(tools))
    code, text = check(report, "--level", "main")
    assert code and "CMake was not found" in text and "XeLaTeX was not found" in text, text


@pytest.mark.skipif(shutil.which("xelatex") is None, reason="XeLaTeX is not installed")
def test_documents_are_built_and_their_references_checked(report):
    document = report / "latex/report/report.tex"
    code, text = check(report, "--level", "dev")
    assert code == 0 and "latex/report/report.tex\n  built\n  ok" in text, text
    assert "Passed for dev." in text and "NOT CHECKED" not in text, text
    assert "report.tex still has its example text" in check(report, "--level", "main")[1]
    working = document.read_text(encoding="utf-8")
    label = "fig:" + "blåbær" * 20
    document.write_text(
        working.replace("Write here.", rf"See~\ref{{{label}}} and \cite{{nobody}}."),
        encoding="utf-8",
    )
    code, text = check(report, "--level", "main")
    assert code and "references lead nowhere" in text, text
    assert "citation nobody" in text and f"reference {label}" in text, text
    document.write_text(working.replace("Write here.", r"\nonsense"), encoding="utf-8")
    code, text = check(report, "--level", "main")
    assert code and "it does not build" in text and "Undefined control sequence" in text, text


def versions(repository: Path, *arguments: str) -> str:
    """Run the version command, which must work, and return what it printed."""
    result = run(sys.executable, ".smia/version.py", *arguments, cwd=repository)
    assert result.returncode == 0, result.stderr
    return result.stdout


def version_table(repository: Path) -> dict[str, list[str]]:
    """Return the shown versions: from main, and from dev if that is newer."""
    lines = versions(repository).split("\n\n")[0].splitlines()[1:]
    return {line.split()[0]: line.split()[1:] for line in lines}


def test_every_part_starts_with_its_own_version(hardware):
    for name in ("app1", "app2"):
        assert add(hardware, "python", name).returncode == 0
    assert uv(hardware, "lock").returncode == 0
    assert add(hardware, "c", "app1").returncode == 0
    commit_all(hardware)
    assert version_table(hardware) == {
        name: ["(0.1.0)"]
        for name in (
            "project",
            "c/app1",
            "latex/report",
            "platformio/common",
            "platformio/lamp",
            "python/app1",
            "python/app2",
            "stm32/motor",
        )
    }
    assert "will be 1.0.0 or higher" in versions(hardware, "python/app1", "major")
    assert "git tag v0.1.1\n" in versions(hardware, "project", "patch")
    versions(hardware, "platformio/common", "minor")
    versions(hardware, "motor", "patch")
    after = version_table(hardware)
    assert after["python/app1"] == ["(1.0.0)"] and after["platformio/common"] == ["(0.2.0)"]
    assert set(git(hardware, "diff", "--name-only").splitlines()) == {
        "VERSION",
        "platformio/common/library.json",
        "python/app1/pyproject.toml",
        "stm32/motor/VERSION",
        "uv.lock",
    }
    assert "Already up to date" in update(hardware).stdout
    unclear = run(sys.executable, ".smia/version.py", "app1", "minor", cwd=hardware)
    assert "c/app1, python/app1" in unclear.stderr
    assert (
        "There is no part"
        in run(sys.executable, ".smia/version.py", "app9", "minor", cwd=hardware).stderr
    )


@pytest.mark.parametrize(
    ("bump", "version"), [("patch", "1.4.3"), ("minor", "1.5.0"), ("major", "2.0.0")]
)
def test_the_numbers_after_the_raised_one_become_0(report, bump, version):
    (report / "VERSION").write_text("1.4.2\n")
    versions(report, "project", bump)
    assert (report / "VERSION").read_text() == f"{version}\n"


class Hosted:
    """A project with a copy that stands in for GitHub, and gives out versions as it does."""

    def __init__(self, folder: Path, remote: Path) -> None:
        self.folder, self.remote, self.runs = folder, remote, 0
        git(folder, "init", "--bare", "--initial-branch=main", str(remote))
        git(folder, "remote", "add", "origin", remote.as_uri())

    def work(self, branch: str, *names: str) -> None:
        """Commit a change to each file, on a branch."""
        git(self.folder, "switch", branch)
        for name in names:
            path = self.folder / name
            text = path.read_text(encoding="utf-8")
            path.write_text(f"{text}\nWork on {branch}.\n", encoding="utf-8")
        commit_all(self.folder)

    def merge(self, source: str, target: str, *options: str) -> None:
        git(self.folder, "switch", target)
        git(self.folder, "merge", *(options or ("--no-ff",)), "--no-edit", source)

    def push(self, branch: str, merged: str = "", before: str | None = None) -> set[str]:
        """Push a branch, run the version job, and return the new tags."""
        old = run("git", "rev-parse", "--verify", "--quiet", branch, cwd=self.remote)
        git(self.folder, "push", "origin", branch)
        return self.publish(branch, before or old.stdout.strip() or "0" * 40, merged)

    def publish(self, branch: str, before: str, merged: str = "") -> set[str]:
        self.runs += 1
        clone = self.remote.parent / f"run{self.runs}"
        git(self.folder, "clone", "--quiet", "--branch", branch, self.remote.as_uri(), str(clone))
        tags = set(git(self.remote, "tag").splitlines())
        own = os.environ | {"GITHUB_ACTIONS": "true", "GITHUB_REF_NAME": branch}
        result = subprocess.run(
            [sys.executable, ".smia/version.py", "--publish"],
            cwd=clone,
            env=own | {"BEFORE": before, "MERGED": merged},
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        return set(git(self.remote, "tag").splitlines()) - tags


APP1, APP2 = "python/app1/README.md", "python/app2/README.md"


@pytest.fixture
def hosted(report, tmp_path):
    """A project with two programs, whose first version is on main."""
    for name in ("app1", "app2"):
        assert add(report, "python", name).returncode == 0
    commit_all(report)
    project = Hosted(report, tmp_path / "project.git")
    assert project.push("main") == {
        "v0.1.0",
        "latex/report/v0.1.0",
        "python/app1/v0.1.0",
        "python/app2/v0.1.0",
    }
    git(report, "switch", "--create", "dev")
    assert project.push("dev") == set()
    return project


def test_merges_raise_only_what_changed(hosted):
    git(hosted.folder, "switch", "--create", "feature")
    hosted.work("feature", APP1)
    hosted.merge("feature", "dev")
    assert hosted.push("dev") == {"v0.1.1", "python/app1/v0.1.1"}
    hosted.work("dev", APP1, APP2)
    assert hosted.push("dev") == {"v0.1.2", "python/app1/v0.1.2", "python/app2/v0.1.1"}
    git(hosted.folder, "fetch", "--tags")
    assert version_table(hosted.folder)["python/app1"] == ["0.1.0", "0.1.2"]

    hosted.merge("dev", "main")
    assert hosted.push("main") == {"v0.2.0", "python/app1/v0.2.0", "python/app2/v0.2.0"}
    git(hosted.folder, "fetch", "--tags")
    table = version_table(hosted.folder)
    assert table["python/app1"] == ["0.2.0"] and table["latex/report"] == ["0.1.0"]

    hosted.work("dev", APP2)
    assert hosted.push("dev") == {"v0.2.1", "python/app2/v0.2.1"}


def test_an_urgent_fix_raises_patch_and_takes_a_free_number(hosted):
    hosted.work("dev", APP1)
    assert hosted.push("dev") == {"v0.1.1", "python/app1/v0.1.1"}
    git(hosted.folder, "switch", "main")
    git(hosted.folder, "switch", "--create", "urgent")
    hosted.work("urgent", APP1)
    hosted.merge("urgent", "main")
    assert hosted.push("main", merged="urgent") == {"v0.1.2", "python/app1/v0.1.2"}

    versions(hosted.folder, "project", "major")
    commit_all(hosted.folder)
    assert hosted.push("main") == {"v1.0.0"}


@pytest.mark.parametrize("way", ["--squash", "--ff-only"])
def test_every_way_to_merge_dev_raises_minor(hosted, way):
    hosted.work("dev", APP1)
    hosted.push("dev")
    hosted.merge("dev", "main", way)
    if way == "--squash":
        commit_all(hosted.folder)
    before = git(hosted.remote, "rev-parse", "main")
    expected = {"v0.2.0", "python/app1/v0.2.0"}
    assert hosted.push("main", merged="dev") == expected
    assert hosted.publish("main", before, merged="dev") == set()  # The run is started again.


def test_dev_made_from_main_gives_no_version(hosted):
    """The check on main is still running when dev is updated, as on GitHub."""
    before = git(hosted.remote, "rev-parse", "main")
    git(hosted.folder, "switch", "main")
    git(hosted.folder, "switch", "--create", "urgent")
    hosted.work("urgent", APP1)
    hosted.merge("urgent", "main")
    git(hosted.folder, "push", "origin", "main")
    hosted.merge("main", "dev", "--ff-only")
    assert hosted.push("dev") == set()
    assert hosted.publish("main", before, "urgent") == {"v0.1.1", "python/app1/v0.1.1"}


def test_the_owner_chooses_a_major_version(hosted):
    git(hosted.folder, "switch", "dev")
    versions(hosted.folder, "app1", "major")
    commit_all(hosted.folder)
    assert hosted.push("dev") == {"v0.1.1", "python/app1/v0.1.1"}
    hosted.merge("dev", "main")
    assert hosted.push("main") == {"v0.2.0", "python/app1/v1.0.0"}
    hosted.work("dev", APP1)
    hosted.push("dev")
    hosted.merge("dev", "main")
    assert hosted.push("main") == {"v0.3.0", "python/app1/v1.1.0"}


def test_a_run_that_failed_is_made_up_for_by_the_next(hosted):
    hosted.work("main", APP1)
    git(hosted.folder, "push", "origin", "main")  # Its check failed, so nothing was published.
    hosted.work("main", APP2)
    assert hosted.push("main") == {"v0.1.1", "python/app1/v0.1.1", "python/app2/v0.1.1"}


def test_a_new_part_starts_as_a_preview_on_dev(hosted):
    git(hosted.folder, "switch", "dev")
    assert add(hosted.folder, "c", "extra").returncode == 0
    commit_all(hosted.folder)
    assert hosted.push("dev") == {"v0.1.1", "c/extra/v0.0.1"}
    hosted.merge("dev", "main")
    assert hosted.push("main") == {"v0.2.0", "c/extra/v0.1.0"}


def changelog(repository: Path, *arguments: str) -> str:
    """Run the changelog command, which must work, and return what it printed."""
    result = run(sys.executable, ".smia/changelog.py", *arguments, cwd=repository)
    assert result.returncode == 0, result.stderr
    return result.stdout


def write_entry(repository: Path, name: str, section: str, point: str) -> None:
    """Start an entry, and write one point in it."""
    assert f"Added '{name}'" in changelog(repository, name)
    path = repository / "CHANGELOG.md"
    text = path.read_text(encoding="utf-8")
    empty = f"### {section}\n\n-\n"
    path.write_text(text.replace(empty, empty[:-1] + f" {point}\n", 1), encoding="utf-8")


def headings(repository: Path) -> list[str]:
    text = (repository / "CHANGELOG.md").read_text(encoding="utf-8")
    return [line for line in text.splitlines() if line.startswith("## ")]


def test_the_changelog_gets_its_numbers_from_main(hosted):
    folder = hosted.folder
    write_entry(folder, "Lib update", "New things", "app1: a motor")
    hosted.work("dev", APP1)
    assert hosted.push("dev") == {"v0.1.1", "python/app1/v0.1.1"}
    git(folder, "fetch", "--tags")
    assert "nothing new to number" in changelog(folder)  # A preview gives no number.
    hosted.merge("dev", "main")
    assert "v0.2.0" in hosted.push("main")
    git(folder, "switch", "dev")
    git(folder, "fetch", "--tags")
    write_entry(folder, "Lib update", "Bug fixes", "app1: the motor stops")
    assert headings(folder) == ["## Lib update", "## 0.2.0 Lib update"]
    hosted.work("dev", APP1)
    hosted.push("dev")
    hosted.merge("dev", "main")
    assert "v0.3.0" in hosted.push("main")
    git(folder, "fetch", "--tags")
    changelog(folder)
    assert headings(folder) == ["## 0.3.0 Lib update", "## 0.2.0 Lib update"]


def test_an_old_changelog_is_kept(report):
    path = report / "CHANGELOG.md"
    old = "# Updates\r\n\r\n## 1.0.0 Start\r\n\r\n# template\r\n\r\n## x.x.x update\r\n"
    path.write_bytes(old.encode())
    changelog(report, "Next")
    new = path.read_bytes().decode()
    assert new.startswith("# Updates\r\n\r\n## Next\r\n") and new.endswith(old[13:])
    assert "\n" not in new.replace("\r\n", "")


def test_the_check_reminds_of_the_changelog(hosted):
    folder = hosted.folder
    git(folder, "fetch", "--tags")
    assert changelog(folder, "--check") == ""  # Nothing changed.
    hosted.work("dev", APP1)
    assert "says nothing about what changed after 0.1.0" in changelog(folder, "--check")
    assert "REMINDER: CHANGELOG.md says nothing" in check(folder)[1]
    changelog(folder, "Empty")
    assert "says nothing" in changelog(folder, "--check")
    write_entry(folder, "Motor", "Breaking changes", "app1: other names")
    assert "consider a major version" in changelog(folder, "--check")
    versions(folder, "project", "major")
    assert changelog(folder, "--check") == ""


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in for gh is a shell script")
def test_github_shows_the_new_entries_as_a_release(hosted, tmp_path, monkeypatch):
    fake = tmp_path / "bin/gh"
    fake.parent.mkdir()
    fake.write_text(f'#!/bin/sh\necho "$@" >> {tmp_path}/call\ncat >> {tmp_path}/call\n')
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake.parent}{os.pathsep}{os.environ['PATH']}")
    write_entry(hosted.folder, "Motor", "New things", "app1: a motor")
    hosted.work("dev", APP1)
    hosted.push("dev")
    assert not (tmp_path / "call").exists()
    hosted.merge("dev", "main")
    hosted.push("main")
    assert (tmp_path / "call").read_text() == (
        "release create v0.2.0 --verify-tag --title v0.2.0 Motor --notes-file -\n"
        "### New things\n\n- app1: a motor"
    )


def with_app(base: Path, repository: Path, text: str = "") -> None:
    """Add a program with windows, and what its style says about programs."""
    style = base / "styles/test/style.toml"
    style.write_text(style.read_text(encoding="utf-8") + text, encoding="utf-8")
    assert add(repository, "python", "tool").returncode == 0
    settings = repository / "smia.toml"
    old = settings.read_text(encoding="utf-8")
    settings.write_text(f'apps = ["tool"]\n{old}', encoding="utf-8")


LOOK = "python/tool/src/tool/look.py"


def test_a_program_gets_the_look_of_its_style(smia, base, report):
    with_app(base, report, '\n[app]\ngap = 9\n\n[app.colors]\nfocus = "4D8DFF"\n')
    assert "python/ruff.toml" not in update(report).stdout
    look = (report / LOOK).read_text(encoding="utf-8")
    values = json.loads((report / ".smia/style.json").read_text(encoding="utf-8"))["app"]
    css = (report / ".smia/style.css").read_text(encoding="utf-8")
    for line in ('MAIN = "#1F4E79"', 'MAIN_TEXT = "#FFFFFF"', 'FOCUS = "#4D8DFF"', "GAP = 9"):
        assert f"\n{line}\n" in look
    assert values["theme"] == "light" and values["colors"]["main"] == "#1F4E79"
    assert "--app-main: #1F4E79;" in css and "--app-gap: 9px;" in css
    assert "[tool.ruff]" not in look
    assert "Already up to date" in update(report).stdout

    text = (report / "smia.toml").read_text(encoding="utf-8")
    (report / "smia.toml").write_text(text.replace('["tool"]', "[]"), encoding="utf-8")
    assert update(report).returncode == 0
    assert not (report / LOOK).exists() and (report / "python/ruff.toml").exists()


def test_the_checks_leave_the_look_alone(smia, base, report):
    shutil.rmtree(report / "latex")
    with_app(base, report)
    assert update(report).returncode == 0
    before = (report / LOOK).read_bytes()
    finish_texts(report)
    code, text = check(report, "--level", "main")
    assert code == 0 and "Passed for main" in text, text
    assert run(sys.executable, ".smia/format.py", cwd=report).returncode == 0
    assert (report / LOOK).read_bytes() == before


@pytest.mark.skipif(not shutil.which("xvfb-run"), reason="there is no virtual screen here")
def test_the_check_gives_window_tests_a_screen(program, monkeypatch):
    tests = program / "python/tool/tests/test_window.py"
    tests.write_text(
        "import os\n\n\ndef test_there_is_a_screen():\n    assert os.environ.get('DISPLAY')\n"
    )
    monkeypatch.delenv("DISPLAY", raising=False)
    code, text = check(program)
    assert code == 0 and "Passed for dev" in text, text


def test_an_own_look_is_only_replaced_on_request(smia, base, report):
    with_app(base, report)
    (report / LOOK).write_text("mine = True\n")
    result = update(report)
    assert result.returncode and LOOK in result.stderr
    commit_all(report)
    result = run(sys.executable, ".smia/update.py", "--replace-edited", cwd=report)
    assert result.returncode == 0 and "class Card" in (report / LOOK).read_text(encoding="utf-8")


def test_the_update_on_github_commits_a_new_look(smia, base, report, monkeypatch):
    with_app(base, report)
    commit_all(report)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert update(report).returncode == 0
    git(report, "add", "--update")
    assert LOOK in git(report, "diff", "--cached", "--name-only")


def test_a_dark_style_makes_dark_programs(smia, base, report):
    dark = {"page": "0E100F", "surface": "1A1D1B", "text": "E8EBE3", "primary": "A9C25D"}
    lines = "\n".join(f'{role} = "{colour}"' for role, colour in dark.items())
    with_app(base, report, f"\n[colors_dark]\n{lines}\n")
    assert update(report).returncode == 0
    look = (report / LOOK).read_text(encoding="utf-8")
    assert 'CARD = "#1A1D1B"' in look and 'MAIN_TEXT = "#000000"' in look


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('[app]\ntheme = "blue"', 'must be "dark" or "light"'),
        ("[app]\ngap = 2.5", "gap under [app] must be a whole number"),
        ("[app]\nfont = 3", "must be the name of one font"),
        ("[app]\ncorners = 3", "[app] can't have corners"),
        ('[app.colors]\nmain = "red"', "must look like 005049"),
        ('[app.colors]\nborder = "112233"', "[app.colors] can't have border"),
    ],
)
def test_mistakes_in_the_look_are_explained(smia, base, report, text, message):
    style = base / "styles/test/style.toml"
    style.write_text(f"{style.read_text(encoding='utf-8')}\n{text}\n", encoding="utf-8")
    result = update(report)
    assert result.returncode and message in result.stderr


def test_text_that_is_hard_to_read_gives_a_note(smia, base, report):
    with_app(base, report, '\n[app.colors]\nmuted = "EEEEEE"\n')
    result = update(report)
    assert result.returncode == 0 and "hard to read: muted on card" in result.stdout


def test_an_app_must_be_a_python_part(report):
    settings = report / "smia.toml"
    old = settings.read_text(encoding="utf-8")
    settings.write_text(f'apps = ["nothing"]\n{old}', encoding="utf-8")
    assert "names nothing" in update(report).stderr
    settings.write_text(f'apps = "nothing"\n{old}', encoding="utf-8")
    assert "must be a list" in update(report).stderr


def test_the_look_works_in_a_real_window(tmp_path):
    """Open the sample, press what can be pressed, and close it."""
    script = tmp_path / "open.py"
    script.write_text(
        "import sys\n"
        f"sys.path.insert(0, {str(SOURCE / 'apps/tkinter')!r})\n"
        "try:\n"
        "    import tkinter as tk\n"
        "except ImportError:\n"
        "    sys.exit(77)\n"
        "try:\n"
        "    tk.Tk().destroy()\n"
        "except tk.TclError:\n"
        "    sys.exit(77)\n"
        "import look\n"
        "root = look.sample()\n"
        "root.update()\n"
        "card = next(w for w in root.winfo_children() if isinstance(w, look.Card))\n"
        "card.tip.toggle()\n"
        "root.update()\n"
        "assert look.Tip.shown is card.tip\n"
        "card.tip.toggle()\n"
        "assert look.Tip.shown is None\n"
        "pill = look.Pill(card, 'good', 'Tested')\n"
        "pill.set('none', 'No setting')\n"
        "assert pill.cget('text') == 'No setting'\n"
        "assert root.winfo_width() > 300\n"
        "root.destroy()\n",
        encoding="utf-8",
    )
    screen = ["xvfb-run", "-a"] if shutil.which("xvfb-run") else []
    result = run(*screen, sys.executable, script, cwd=tmp_path)
    if result.returncode == 77:
        pytest.skip("this Python has no Tkinter, or there is no screen")
    assert result.returncode == 0, result.stdout + result.stderr


def test_a_new_project_gets_the_newest_version_from_main(released, smia, tmp_path):
    """A preview from dev is not offered, though its number is higher."""
    for folder in (released, released / "styles/test"):
        git(folder, "switch", "--create", "dev")
        git(folder, "commit", "--allow-empty", "--message", "On dev")
        git(folder, "tag", "v0.1.1")
        git(folder, "push", "origin", "dev", "v0.1.1")
        git(folder, "switch", "main")
    # GitHub can have dev as the default branch.
    git(tmp_path / "test.git", "symbolic-ref", "HEAD", "refs/heads/dev")
    project = tmp_path / "new"
    assert smia("new", project, "--style", "test", "--license", "MIT").returncode == 0
    settings = tomllib.loads((project / "smia.toml").read_text(encoding="utf-8"))
    assert settings["smia_version"] == settings["style_version"] == "v0.1.0"


def test_versions_are_only_given_out_on_github(report):
    result = run(sys.executable, ".smia/version.py", "--publish", cwd=report)
    assert result.returncode and "GitHub gives out the versions" in result.stderr


def test_an_older_check_workflow_is_replaced_unless_it_was_changed(report, monkeypatch):
    old = """# Checks the code as strictly as the branch requires. A pull request is checked
# as the branch it goes to. It is the same check as `smia check` on a computer.
name: Check

on:
  push:
    branches: [main, dev]
  pull_request:

permissions:
  contents: read

jobs:
  check:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v10.4.2
      - run: uv run .smia/check.py
"""
    workflow = report / ".github/workflows/check.yml"
    new = workflow.read_bytes()
    workflow.write_text(old, encoding="utf-8", newline="\n")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")  # A workflow may not change workflows.
    assert "Already up to date" in update(report).stdout
    monkeypatch.delenv("GITHUB_ACTIONS")
    assert "check.yml" in update(report).stdout
    assert workflow.read_bytes() == new
    workflow.write_text(old + "# mine\n", encoding="utf-8")
    assert "Already up to date" in update(report).stdout


def test_update_adds_only_the_versions_that_are_missing(course, monkeypatch):
    (course / "VERSION").unlink()
    (course / "c/extra/VERSION").unlink()
    (course / "c/build").mkdir()
    (course / "c/build/made.txt").touch()
    (course / "latex/report/VERSION").write_text("3.2.1\n")
    commit_all(course)
    git(course, "tag", "v2.0.0")
    git(course, "tag", "python/assignment_1/v7.0.0")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert "c/extra/VERSION" in update(course).stdout
    assert (course / "VERSION").read_text() == "2.0.0\n"
    assert (course / "c/extra/VERSION").read_text() == "0.1.0\n"
    assert (course / "latex/report/VERSION").read_text() == "3.2.1\n"
    assert not (course / "c/build/VERSION").exists()
    assert "Already up to date" in update(course).stdout
    git(course, "add", "--update")  # As the workflow does.
    assert git(course, "diff", "--cached", "--name-only").splitlines() == [
        "VERSION",
        "c/extra/VERSION",
    ]


def test_format_changes_only_code_that_needs_it(course):
    check = (sys.executable, ".smia/format.py", "--check")
    result = run(*check, cwd=course)
    assert result.returncode == 0, result.stdout + result.stderr
    messy = {
        "python/assignment_1/src/assignment_1/main.py": "import sys\nimport os\nx = {'a':1}\n",
        "c/extra/src/extra.c": "int extra_add(int a,int b){return a+b;}\n",
    }
    for name, text in messy.items():
        (course / name).write_text(text)
    other = course / "c/extra/vendor/other.c"
    other.parent.mkdir()
    other.write_text("int  x;\n")
    assert run(*check, cwd=course).returncode
    assert (course / "c/extra/src/extra.c").read_text() == messy["c/extra/src/extra.c"]
    assert run(sys.executable, ".smia/format.py", cwd=course).returncode == 0
    assert run(*check, cwd=course).returncode == 0
    assert 'x = {"a": 1}' in (course / "python/assignment_1/src/assignment_1/main.py").read_text()
    assert other.read_text() == "int  x;\n"


@pytest.mark.parametrize(
    "name", ["assignment_1", "Assignment-1", "json", "class", "2nd", "../up", "con"]
)
def test_add_refuses_names_that_are_taken_or_unsafe(course, name):
    result = add(course, "python", name)
    assert result.returncode and result.stderr
    assert git(course, "status", "--porcelain") == ""


def test_add_leaves_an_own_python_setup_alone(report):
    own = report / "pyproject.toml"
    own.write_text('[project]\nname = "mine"\nversion = "1"\n')
    result = add(report, "python", "tool")
    assert result.returncode and "[tool.uv.workspace]" in result.stderr
    assert not (report / "python").exists()


def test_formatting_rules_follow_the_toolbox(base, course):
    rules = base / "toolbox/python/ruff.toml"
    rules.write_text(rules.read_text().replace("100", "88"))
    assert update(course).returncode == 0
    assert "88" in (course / "python/ruff.toml").read_text()
    own = course / "c/.clang-format"
    own.write_text(own.read_text() + "# mine\n")
    result = update(course)
    assert result.returncode and "c/.clang-format" in result.stderr


def new_rules(base: Path) -> None:
    """Publish v0.2.0 of the Toolbox, with other rules for Python."""
    rules = base / "toolbox/python/ruff.toml"
    rules.write_text(rules.read_text().replace("100", "88"))
    release(base / "toolbox", "v0.2.0")


def test_a_project_chooses_its_formatting_rules(released, course):
    new_rules(released)
    assert "Already up to date" in update(course).stdout
    change_setting(course, 'toolbox_version = "v0.1.0"', 'toolbox_version = "v0.2.0"')
    result = update(course)
    assert result.returncode == 0 and "Formatting rules: v0.2.0" in result.stdout, result.stderr
    assert "88" in (course / "python/ruff.toml").read_text()
    assert "Already up to date" in update(course).stdout
    (course / "c/.clang-format").unlink()
    assert add(course, "c", "later").returncode == 0
    change_setting(course, 'toolbox_version = "v0.2.0"', 'toolbox_version = "v9.0.0"')
    result = update(course)
    assert result.returncode and "Could not get version v9.0.0" in result.stderr


def test_a_local_smia_can_also_use_one_toolbox_version(released, course):
    new_rules(released)
    settings = course / "smia.toml"
    text = settings.read_text(encoding="utf-8")
    text = re.sub(r"^smia.*\n", "", text, flags=re.MULTILINE)
    settings.write_text(f'{text}smia = "{released.as_posix()}"\n', encoding="utf-8")
    assert "Already up to date" in update(course).stdout
    change_setting(course, 'toolbox_version = "v0.1.0"\n', "")
    assert "python/ruff.toml" in update(course).stdout


def test_rules_come_with_the_smia_version(released, course):
    """This is for a project without its own toolbox_version line."""
    change_setting(course, 'toolbox_version = "v0.1.0"\n', "")
    new_rules(released)
    assert "Already up to date" in update(course).stdout
    change = released / "toolbox.toml"
    change.write_text(change.read_text().replace("v0.1.0", "v0.2.0"))
    release(released, "v0.2.0")
    change_setting(course, 'smia_version = "v0.1.0"', 'smia_version = "v0.2.0"')
    result = update(course)
    assert result.returncode == 0, result.stderr
    assert "88" in (course / "python/ruff.toml").read_text()


@pytest.fixture
def hardware(report):
    for kind, name in (("platformio", "lamp"), ("platformio", "common"), ("stm32", "motor")):
        result = add(report, kind, name)
        assert result.returncode == 0, result.stderr
    return report


def test_platformio_part_has_the_standard_folders(hardware):
    for name in (
        "platformio.ini",
        "include",
        "lib/lamp/lamp.cpp",
        "src/main.cpp",
        "test/test_lamp/test_main.cpp",
    ):
        assert (hardware / "platformio/lamp" / name).exists()
    assert "stm32 yet" in add(hardware, "stm32", "common").stderr


@pytest.mark.skipif(shutil.which("cmake") is None, reason="CMake is not installed")
def test_stm32_logic_is_tested_without_a_chip(hardware):
    part = hardware / "stm32/motor"
    for command in (
        ("cmake", "-S", "app", "-B", "build/app"),
        ("cmake", "--build", "build/app"),
        ("ctest", "--test-dir", "build/app", "-C", "Debug"),
    ):
        result = run(*command, cwd=part)
        assert result.returncode == 0, result.stdout + result.stderr
    assert "100% tests passed" in result.stdout


def test_format_leaves_files_from_cubemx_alone(hardware):
    generated = hardware / "stm32/motor/Core/Src/main.c"
    generated.parent.mkdir(parents=True)
    generated.write_text("int  x;\n")
    own = hardware / "stm32/motor/app/src/motor.c"
    own.write_text("int  y;\n")
    result = run(sys.executable, ".smia/format.py", cwd=hardware)
    assert result.returncode == 0, result.stdout + result.stderr
    assert generated.read_text() == "int  x;\n"
    assert own.read_text() == "int y;\n"
    assert "DisableFormat: true" in (hardware / "stm32/.clang-format").read_text()


SHIMS = sorted(path.stem for path in (SOURCE / "kinds").glob("*.toml"))


def test_every_other_kind_gets_a_folder_that_is_listed_as_not_checked(report):
    shutil.rmtree(report / "latex")  # Nothing here can be checked.
    for kind in SHIMS:
        result = add(report, kind, "thing")
        assert result.returncode == 0 and "NOT CHECKED" in result.stdout, result.stderr
        definition = tomllib.loads((SOURCE / f"kinds/{kind}.toml").read_text(encoding="utf-8"))
        assert definition.keys() <= {"title", "tool", "start", "tip", "ignore", "binary", "folders"}
        text = (report / kind / "thing/README.md").read_text(encoding="utf-8")
        assert text.startswith("# Thing\n") and "**Not checked:**" in text
        for folder in definition.get("folders", {}):
            assert (report / kind / "thing" / folder).is_dir()
    for arguments in ((), ("--level", "main")):
        _, text = check(report, *arguments, GITHUB_ACTIONS="true", GITHUB_REF_NAME="try")
        listed = text.split("NOT CHECKED")[1].splitlines()[0]
        assert all(f"{kind}/thing" in listed for kind in SHIMS), text
        assert "::warning title=Not checked by smia::" in text
        assert "Passed" not in text


def test_git_leaves_out_the_right_files_and_knows_which_are_not_text(report):
    for kind in ("solidworks", "affinity", "kicad"):
        assert add(report, kind, "thing").returncode == 0
    ignored = (
        "solidworks/thing/models/~$arm.SLDPRT",
        "affinity/thing/source/logo.afdesign~lock~",
        "kicad/thing/board/#auto_saved_files#",
        "kicad/thing/board/lamp-backups/lamp.zip",
    )
    assert git(report, "check-ignore", "--no-index", *ignored).count("\n") == 3
    kept = ("solidworks/thing/models/arm.SLDPRT", "kicad/thing/board/lamp.kicad_pcb")
    assert run("git", "check-ignore", "--no-index", *kept, cwd=report).returncode == 1
    for file in ("arm.SLDPRT", "arm.sldprt"):
        name = f"solidworks/thing/models/{file}"
        assert git(report, "check-attr", "text", "--", name).endswith("text: unset")


def test_a_project_from_before_a_kind_has_to_update_first(smia, base, report):
    known = report / ".smia/not_checked.json"
    known.unlink()
    result = add(report, "solidworks", "arm")
    assert result.returncode and "smia update" in result.stderr
    assert not (report / "solidworks").exists()
    assert smia("reload", report).returncode == 0
    assert add(report, "solidworks", "arm").returncode == 0
    assert "solidworks yet" in add(report, "solidworks", "common").stderr


def test_update_leaves_an_own_folder_with_the_name_of_a_kind_alone(smia, report):
    (report / "web/src").mkdir(parents=True)
    (report / "web/src/index.html").write_text("mine")
    assert add(report, "media", "film").returncode == 0
    assert (report / "media/film/VERSION").read_text() == "0.1.0\n"
    assert smia("reload", report).returncode == 0
    assert [path.name for path in (report / "web/src").iterdir()] == ["index.html"]


def test_every_kind_is_on_the_roadmap_and_in_one_place():
    supported = {path.name for path in (SOURCE / "parts").iterdir()}
    assert not supported & set(SHIMS)
    roadmap = (SOURCE / "ROADMAP.md").read_text(encoding="utf-8")
    readme = (SOURCE / "README.md").read_text(encoding="utf-8")
    assert not [kind for kind in SHIMS if f"**`{kind}`**" not in roadmap]
    assert not [kind for kind in SHIMS if f"`{kind}`" not in readme]


@pytest.fixture
def command(base):
    """The installed command. It runs in the folder it is given."""

    def call(folder: Path, *arguments: object) -> subprocess.CompletedProcess:
        return run(sys.executable, base / "smia_command.py", *arguments, cwd=folder)

    return call


def test_the_command_works_from_any_folder(command, tmp_path):
    result = command(tmp_path, "new", "my project", "--style", "test", "--license", "MIT")
    assert result.returncode == 0, result.stderr
    project = tmp_path / "my project"
    assert command(project, "add", "python", "tool").returncode == 0
    deep = project / "python/tool/src/tool"
    assert command(deep, "add", "tex", "report").returncode == 0
    assert (project / "latex/report/report.tex").is_file()
    assert "Already up to date" in command(deep, "update").stdout
    assert "Already up to date" in command(deep, "reload").stdout
    assert "Already up to date" in command(tmp_path, "reload", "my project").stdout
    (deep / "main.py").write_text("x = {'a':1}\n")
    assert command(deep, "format", "--check").returncode
    assert command(deep, "format").returncode == 0
    assert command(deep, "format", "--check").returncode == 0
    listed = command(deep, "build", "--list").stdout
    assert listed == str(project / "latex/report/report.tex")


def test_the_command_says_when_it_is_outside_a_project(command, tmp_path):
    for name in ("add", "update", "build", "format"):
        result = command(tmp_path, name)
        assert result.returncode and "not in a project" in result.stderr
    assert "no command 'biuld'" in command(tmp_path, "biuld").stderr
    assert "smia add KIND NAME" in command(tmp_path).stdout


def test_the_command_uses_the_version_the_project_names(released, command, report):
    template = released / "parts/tex/part/@name@.tex"
    template.write_text("% changed after v0.1.0\n")
    (released / "project/build.py").write_text("print('changed after v0.1.0')\n")
    assert command(report, "add", "tex", "paper").returncode == 0
    assert "changed" not in (report / "latex/paper/paper.tex").read_text()
    assert "Already up to date" in command(report, "update").stdout
    assert "changed" not in command(report, "build", "--list").stdout


def test_the_command_repairs_a_project_without_its_scripts(command, report):
    shutil.rmtree(report / ".smia")
    assert "smia update" in command(report, "format").stderr
    assert command(report, "update").returncode == 0
    assert git(report, "status", "--porcelain") == ""
