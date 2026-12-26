# smia

Start repositories that are well organised from the first day, add parts to them
with one command, and change their style in one place.

This is an early version. It handles Python, C, PlatformIO, STM32 and LaTeX
parts, folders for many other kinds of files, formatting, licenses, and the colours, fonts and logos for documents, programs and
websites.

You need [uv](https://docs.astral.sh/uv/) and Git. Documents also need XeLaTeX
(MiKTeX on Windows, TeX Live on Ubuntu), and C parts need CMake and a C compiler.

## Install the command

Get the finished version, which is the branch `main`, and install the command from its
folder:

```
git clone --branch main https://github.com/VikingInOrbit/smia.git
cd smia
uv tool install --editable .
uv tool update-shell
```

Without `--branch main`, you may get `dev`: a preview, whose checks may have failed. Use
that one only to change smia itself. `git switch main` takes you back to the finished
version, and `git pull` gets the newest.

Open a new terminal, and `smia --help` works from any folder. To use it in a
PowerShell window that is already open, run this there:

```
$env:Path = "$(uv tool dir --bin);$env:Path"
```

The command uses the files in this folder as they are, so changes here take effect
at once. Install it again if you move the folder. Keep the `--editable .`: without
it, uv installs another project from PyPI that is also called smia.

In a project, `smia` finds the project you are in, also from a subfolder, and
runs that project's own scripts. A project that names a version therefore acts the
same for everyone. The command is only a shortcut:

| Command | The same without it |
| --- | --- |
| `smia new`, `adopt` or `reload` | `uv run smia.py new`, `adopt` or `reload`, in this folder |
| `smia add`, `update`, `build`, `check`, `format` or `version` | `uv run .smia/add.py` and so on, in the project's top folder |

## Start a repository

```
smia new my_course --style test --license MIT
```

It is made in the folder you are in. It starts with a README, a license,
`.gitignore` and the settings. Nothing is committed for you.

- Styles: the names in `styles.toml`.
- Licenses: `MIT`, `Apache-2.0`, `GPL-3.0-only`, `CC-BY-4.0`, `All-rights-reserved`.
- Add `--visibility public` if others will see the repository. You get a warning
  if its style is private, because the repository holds a copy of the logos.

## Add parts

```
smia add python assignment_1
smia add python assignment_2
smia add c extra
smia add tex report
```

Each part gets a folder of its own under its language, with its own source and
tests. A name that exists is refused, so nothing is overwritten. The name
`common` makes a Python, C or PlatformIO part for code that the others share.

```text
my_course/
  pyproject.toml              one uv setup for every Python part
  python/
    ruff.toml                 formatting rules
    assignment_1/
      pyproject.toml
      src/assignment_1/       __init__.py, main.py
      tests/
  c/
    CMakeLists.txt            finds every C part by itself
    .clang-format             formatting rules
    extra/                    include, src, tests
  latex/
    report/report.tex
  platformio/
    lamp/                     platformio.ini, include, lib, src, test
  stm32/
    motor/                    STM32CubeMX makes its files here
      app/                    your own code: include, src, tests
```

| To | Run |
| --- | --- |
| Run a Python part | `uv run --package assignment-1 assignment_1` |
| Test every Python part | `uv run --all-packages pytest` |
| Check the Python parts, C parts and documents as strictly as the branch requires | `smia check` |
| Build and test every C part, in `c` | `cmake --workflow --preset check` |
| Add a board and build, in a PlatformIO part | `uvx platformio project init --board uno`, then `uvx platformio run --environment uno` |
| Build every document | `smia build` |
| Format all the code | `smia format` |
| Only check the formatting | `smia format --check` |

STM32CubeMX makes the project files for your chip, so an STM32 part starts with
only the `app` folder and a README that shows how to connect the two.

The formatting rules come from the Toolbox, a repository of its own with a folder
per language. `toolbox.toml` says where it lives. To give a project new rules, raise
`toolbox_version` in its `smia.toml`, run `smia update`, and then `smia format`. Folders named `vendor` or
`third_party`, and everything STM32CubeMX makes, are left alone.

The files a part starts with are in `parts`.

## Add files of other kinds

```
smia add solidworks bracket
smia add affinity logo
```

These kinds are only a folder so far. It has a README, subfolders, and rules that tell
Git what to leave out and which files are not text. smia can't build or check what you
put there, and `smia check` lists it as not checked.

| For | Kinds |
| --- | --- |
| Design and making | `affinity`, `blender`, `drawio`, `kicad`, `laser`, `media`, `print3d`, `simulation`, `solidworks` |
| Programs | `arduino`, `cpp`, `csharp`, `powershell`, `robotstudio`, `ros`, `rust`, `unity`, `web` |
| Data and documents | `notebook`, `office`, `rdf`, `sql` |
| Machines | `server` |
| Anything else | `other` |

In a project made with an older smia, run `smia update` first. If its `smia.toml` has a
`smia_version` line, raise that version before you update.

A kind is one small file in `kinds`, so a new one needs no code:

```toml
title = "Affinity"
tool = "Affinity"                       # What opens the files.
start = "How to begin."                 # Can be left out, like every line below.
tip = "What to remember."
ignore = ["*~lock~"]                    # What Git leaves out.
binary = ["af", "afdesign"]             # Endings of files that are not text.

[folders]
source = "The Affinity files"
exports = "SVG, PDF or PNG files that others use"
```

`ROADMAP.md` lists what each kind needs before smia fully supports it. A kind with real
support has a folder in `parts` instead of a file in `kinds`.

## Check the code

`smia check` looks at the branch you are on, and says what is missing:

| Branch | Needs | If something is missing |
| --- | --- | --- |
| `main` | Tests, 90% coverage, documents that build, formatting, a description on every public Python function and class, and no example text left | It fails |
| `dev` | Tests, 80% coverage and documents that build | You get a warning, and nothing stops |
| Any other | Nothing | It shows what `dev` would say |

`smia check --level main` shows what `main` needs, on any branch. To change the
limits, add this at the end of the repository's `smia.toml`:

```toml
[check]
coverage_dev = 70
coverage_main = 95
```

Every repository gets the workflow `.github/workflows/check.yml`. GitHub then runs the
same check on `main`, on `dev` and on pull requests, and gives out versions after a merge.

Three kinds are checked so far:

| Kind | What the check does |
| --- | --- |
| Python | Runs the tests of each part and measures their coverage |
| C | Builds every part, runs its tests and measures their coverage. A part's coverage counts only its own tests. The function `main` is left out, because a test program can't call it, so keep it short. A `.c` file in `src` that nothing builds is a problem |
| LaTeX | Builds every document that uses `\documentclass{smia}`, and finds each `\ref` and `\cite` that leads nowhere |

Coverage for C needs GCC or Clang. With Visual Studio's compiler the tests still run, and
the check says that coverage was not measured. GitHub measures it, because it checks on
Ubuntu. If CMake or XeLaTeX is missing on your computer, that counts as a problem too.

The others are listed as not checked, and never as passed. On GitHub they are also a
warning on the run's page, because the green tick doesn't count them.

To make GitHub stop a merge to `main` that fails, set a rule once in each repository:

1. Open Settings, Rules, Rulesets, and choose New branch ruleset.
2. Give it a name, and set Enforcement status to Active.
3. Under Target branches, choose "Include by pattern" and write `main`.
4. Tick "Require status checks to pass", and add the check named `check`.
5. Choose Create.

After that, changes reach `main` through a pull request. In a private repository the
rule needs GitHub Pro, which is
[free for students](https://education.github.com/pack). Without it, a failing check
still shows a red cross.

### Use code from a private repository

A Python part can use a part of another repository, at one exact version:

```
uv add --package my_program "shared @ git+https://github.com/you/shared@python/shared/v0.1.0#subdirectory=python/shared"
```

On GitHub, the check needs permission to read that repository if it is private:

1. [Make a token](https://github.com/settings/personal-access-tokens/new?name=Read+shared+code&contents=read&expires_in=366)
   that can only read. Choose "Only select repositories", and pick the ones with
   shared code.
2. Save it in each repository that uses the code. This asks for the token, so it
   doesn't end up in your terminal's history:

   ```
   gh secret set DEPENDENCY_TOKEN --repo you/my_repository
   ```

The token stops working after a year. Make a new one then, and run step 2 again.
The tests never see the token.

## Change a repository's settings

Each repository has a `smia.toml`:

```toml
style = "test"
style_version = "v0.1.0"
visibility = "private"
license = "MIT"
copyright_holder = "Your Name"
copyright_year = 2026
smia = "https://github.com/VikingInOrbit/smia.git"
smia_version = "v0.3.1"
toolbox_version = "v0.1.0"
```

After changing it, run this in the repository:

```
smia update
```

It brings the repository in line with the settings and puts back missing files.
A second run changes nothing. It writes only the files that smia owns: the
`.smia` folder, `LICENSE` and the formatting rules. If you edited one of them, it shows the
difference and changes nothing.

`smia reload path/to/repository` does the same for another repository.

There are three versions, because they change separately. `style_version` is the look,
`toolbox_version` is the formatting rules, and `smia_version` is the page layout and the
tool. `new` fills them in when there are versions to name. While `style_version` and
`smia_version` are missing, the folders on this computer are used as they are. Without
`toolbox_version`, the rules are those that smia names. That line needs smia v0.3.1 or
newer.

## Change a style

Each style is a repository of its own. `styles.toml` says where it lives: in a
folder or at a Git address. A copy of a style in `styles/NAME` in this folder is used before its address, so you
can try a change on this computer before it is on GitHub.

1. Change a colour in the style's `style.toml`.
2. Run `smia update` in a project that uses it, build, and look.
3. When you are happy, give the style a version. In the style's folder:

   ```
   git add --all
   git commit -m "Change the main colour"
   git tag v0.2.0
   ```

4. Name that version in each project that should have it, and update.

A project that names a version keeps it until you change the line. To try
unfinished changes there, take the `style_version` line out for a while.

To add a style, copy the test style's folder, change it, and add a line to
`styles.toml`. Put `private = true` in its `style.toml` if its logos or fonts may
not be published.

## Use the style in programs and websites

The colours, fonts and logos are in every repository's `.smia` folder:

| File | For |
| --- | --- |
| `style.css` | Websites: `color: var(--primary)` and `font-family: var(--font-main)` |
| `style.json` | Programs in any language: `colors.primary` is a value such as `"#1F4E79"` |
| `logo-full.png`, `logo-symbol.png` | Both |
| `background.jpg` or `.png` | Both, if the style has one: `background-image: var(--background-image)` |
| `logo-symbol-black.png`, and `.svg` versions of the logos | Both, if the style has them |

The colour names are `primary`, `accent`, `highlight`, `tint` and `rule`, the same
as in LaTeX. A style can also have colours for dark pages. Put `class="dark"` on a
page, or a part of it, to use them there. Programs find them as `colors_dark`.
A style can have a faint watermark too: `--watermark-image` and `--watermark-opacity`. When you publish a website or package a program, include the files
it uses, because some tools leave out folders that start with a dot.

### Programs with windows

Every Python program with the same style can look the same. Name the ones that have
windows in `smia.toml`, above any `[table]`, and run `smia update`:

```toml
apps = ["my_program"]
```

Each gets the file `src/my_program/look.py`, which only needs Python's own Tkinter:

```python
import tkinter as tk
from tkinter import ttk

from my_program.look import Card, apply, sharp_screen

sharp_screen()  # Before the window is made.
root = tk.Tk()
look = apply(root)
card = Card(root, "Material")
card.pack(padx=look.px(8), pady=look.px(8))
card.row("Thickness", ttk.Spinbox(card), "mm")
root.mainloop()
```

Run `look.py` by itself to see every widget. smia owns the file, so change the look in
the style. `smia check` and `smia format` leave it alone. If the part already has a
`look.py` of its own, commit it, and run `smia update --replace-edited` once.

Websites have the same values as `--app-card`, `--app-gap` and so on in `style.css`, and
programs in other languages find them under `app` in `style.json`.

A style works without saying anything about programs, because smia works it out from
the other colours. To decide more yourself, add this to `style.toml`. Every line can be
left out:

```toml
[app]
theme = "dark"      # or "light"
font = "Segoe UI"
size = 10           # of the text
gap = 8             # between cards and buttons
padding = 14        # inside a card
corner = 6          # of buttons and fields
card_corner = 10

[app.colors]
main = "B81200"     # the one main button
focus = "4D8DFF"    # around the field in use
```

The colours are `page`, `card`, `field`, `button`, `hover`, `line`, `text`, `muted`,
`main`, `main_hover`, `main_text`, `focus` and `warning`, and `good`, `unsure` and
`none` for a status, each with a `_text` colour. An update tells you if a text is hard
to read on its background.

## Let GitHub update a repository

This needs smia and the style on GitHub, with their addresses in
`styles.toml`. Repositories with a `smia_version` line get the workflow
`.github/workflows/update-style.yml`.

Change a version line and push. GitHub then:

1. runs the same `update.py`,
2. builds the documents and saves the PDFs on the workflow's page,
3. puts the result on a branch, with a link for opening a pull request.

Nothing reaches `main` until you merge. If someone edited the style files by
hand, the workflow stops and shows the difference.

For a private style, the repository needs a secret named `STYLE_TOKEN`: a
fine-grained personal access token that can only read the contents of that
style's repository.

## Use the style in an old repository

```
smia adopt path/to/old_repository --style test
```

This stops if there is work that is not committed. It adds the style in one
commit on a new branch, `smia-style`, and leaves your documents as they are.

To move one document over:

1. Replace its class line with `\documentclass{smia}`.
2. Remove the lines that set a font path, `\orglogo`, or load a cover file. The
   style has them.
3. Replace its own colour names with `primary`, `accent`, `highlight`, `tint`
   and `rule`.
4. Run `smia build path/to/document.tex` in that repository.

## Versions

A version is `vMAJOR.MINOR.PATCH`. GitHub gives them out as tags, for smia and for
every project made with it, so nobody makes them by hand:

| Merge | Raises | Example |
| --- | --- | --- |
| A feature branch into `dev` | PATCH | `v0.2.0` to `v0.2.1`, a preview |
| `dev` into `main` | MINOR | `v0.2.1` to `v0.3.0` |
| `dev` into `main`, when you decide that it is a big step | MAJOR | `v0.3.4` to `v1.0.0` |
| An urgent fix straight into `main` | PATCH | `v0.3.0` to `v0.3.1` |

- The first push to `main` makes the branch `dev` on GitHub, if there is none. Get it with
  `git fetch` and `git switch dev`.
- On a pull request, look at the branch it goes to. GitHub suggests `main`, and that
  only gives a PATCH.
- Choose MAJOR when old projects need changes to keep working, or when you want to
  mark a big step.
- Merge `dev` into `main` with "Create a merge commit". After a squash, Git no longer
  sees that `main` has the work, and the next merge gets conflicts.
- A preview from `dev` may have failed its checks. smia only offers projects the
  versions on `main`.
- A published version never changes. If it is wrong, make a new one.

A project has a version, and so has every part, so two programs in one repository can
move separately. Only the parts that changed get a new one. A part's tag starts with its
folder, such as `python/my_program/v0.3.0`.

| Command | What it does |
| --- | --- |
| `smia version` | Shows the versions of the project and of every part |
| `smia version project major` | Makes the next merge into `main` a MAJOR one. Run it on `dev`, and commit |
| `smia version my_program major` | The same for one part |

These are the project's own versions, not `smia_version` or `style_version`. The
number in the files is where a part starts, and the lowest that its next version from
`main` can get: in `pyproject.toml` for Python, `library.json` for a PlatformIO library,
and a file named `VERSION` for the project and all other parts.

An older project gets all this from `smia update` on your computer. The Toolbox and the
styles still get their tags by hand.

### What changed

`CHANGELOG.md` says what is new in each version. Start an entry when you change
something, and fill it in:

```
smia changelog "State machine"
```

It has the headings new things, bug fixes, changes and breaking changes. Leave the ones
you don't need empty, and say which part each point is about. Leave the number out too.
GitHub decides it when `dev` is merged into `main`, and shows the entry with its number
under Releases. The next time you start an entry, the older ones get their numbers in
the file.

The check reminds you if there is no entry, or if breaking changes may deserve a MAJOR
version. It never stops a merge.

## Run the tests

```
uv run pytest
```

They use the test style only. Without XeLaTeX or CMake, the tests that need them
are skipped. GitHub runs them on Windows, Ubuntu and macOS, with the same rules as for
projects: 90% coverage for `main`, and only warnings on `dev`.

## License

smia has the MIT license, in `LICENSE`. A project made with it has the license you
choose for that project. The files that smia puts in a project, such as `.smia` and
the starting code, can be used under the project's own license, without the MIT
notice. Logos and fonts from a style keep the rules of that style.
