# Milestone: support every kind of file

`smia add` can make a folder for each kind below. This is what is left before smia
fully supports them. The order is roughly how much each kind is used today, so the
top is worth doing first. "Shim" means that smia only makes the folder so far.

A kind is done when:

- `smia add` gives it files to start from, or says how its program makes them,
- `smia check` checks it, or checks at least that the exports are there and newer
  than the source,
- it is tested on Windows and Ubuntu, and
- its definition has moved from `kinds` to `parts`.

SolidWorks, Affinity and RobotStudio can't run on GitHub. For those, a check of the
exports is the realistic goal, and people still make the exports by hand.

## Used often

- [ ] **`c`**, starts with code: run the tests in `smia check`, and measure coverage.
- [ ] **`tex`**, starts with a document: build it in `smia check`, and fail on missing
      references.
- [ ] **`solidworks`**, shim: check that each part and assembly has a STEP file, and
      each drawing a PDF. Say when a file is close to GitHub's limit of 100 MB. Decide
      when to use Git LFS, which is free up to 10 GiB of storage and 10 GiB of
      downloads a month.
- [ ] **`laser`**, shim: check that each DXF or SVG can be read, that its shapes are
      closed, and that its size and units are written down.
- [ ] **`print3d`**, shim: check that each model is closed and can be printed, and
      make a picture of it.
- [ ] **`affinity`**, shim: check that each file has an export, and take colours from
      the project's style.
- [ ] **`notebook`**, shim: run each notebook from top to bottom, check that its output
      is cleared, and format the code with the same rules as Python.
- [ ] **`office`**, shim: make the PDFs with LibreOffice.
- [ ] **`web`**, shim: a starting page that uses the project's style, then formatting,
      tests and a build.
- [ ] **`kicad`**, shim: run KiCad's own checks of the schematic and the board, and
      make the PDFs and factory files. KiCad has a command for this that also works on
      GitHub.

## Used sometimes

- [ ] **`platformio`**, starts with code: build it and run its tests in `smia check`.
- [ ] **`stm32`**, starts with code: run the tests of `app` in `smia check`.
- [ ] **`server`**, shim: check playbooks with ansible-lint and services with
      `docker compose config`, and look for passwords.
- [ ] **`powershell`**, shim: check scripts with PSScriptAnalyzer and test them with
      Pester.
- [ ] **`cpp`**, shim: starting code, tests, coverage and formatting, the same way as
      `c`. The formatting rules are already in the Toolbox.
- [ ] **`robotstudio`**, shim: check that the RAPID program is exported as text beside
      the station.
- [ ] **`ros`**, shim: a starting package, then build and test with colcon on Ubuntu.
- [ ] **`csharp`**, shim: starting code, then `dotnet format` and `dotnet test`.
- [ ] **`drawio`**, shim: make the SVG or PDF files.
- [ ] **`arduino`**, shim: decide if `platformio` is enough. If not, build with
      arduino-cli.

## Used in one project, or not lately

- [ ] **`rust`**, shim: `cargo fmt`, `cargo clippy` and `cargo test`.
- [ ] **`rdf`**, shim: check that the files can be read, and run the queries.
- [ ] **`sql`**, shim: check the SQL, and make an empty database from it.
- [ ] **`simulation`**, shim: check that there is a report, and that raw results are
      left out.
- [ ] **`unity`**, shim: check that every file has its `.meta` file. A build needs a
      Unity license.
- [ ] **`media`**, shim: check file sizes, and that it says where the originals are.
- [ ] **`blender`**, shim: make pictures of the models with Blender's own command.
- [ ] **`other`**, shim: stays a plain folder. When the same type turns up there more
      than once, give it a kind of its own.

# Milestone: make it easier to move old code to smia

Found when an old Python library became a smia repository:

- [ ] A kind for a Python library. `smia add python` makes a program, with a `main.py`
      and a start command that a library doesn't need.
- [ ] `smia adopt` asks for a license, and adds the check workflow at once.
- [ ] When an old `pyproject.toml` stops `smia add python`, the message also says what to
      do with a package that has its own `[project]` section.
- [ ] `smia adopt` asks for the version to continue from when there are no tags.
- [ ] A command that moves a part to its own repository, and one that adds a dependency
      on a part in another repository.
