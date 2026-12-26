# Changelog

## Checks for C and LaTeX

### New things

- `smia check` builds and tests C parts, and measures their coverage with the same limits as for Python
- `smia check` builds the documents, and finds references and sources that lead nowhere

### Changes

- A project with C parts or documents can now fail its check on `main` where it passed before
- GitHub installs LaTeX for the check when a project has documents, so that check takes longer. `smia update` on your computer brings the new workflow

## Private code, window tests and dev

### New things

- The check on GitHub can use code from your private repositories, with a secret named `DEPENDENCY_TOKEN`
- Tests that open windows also run on GitHub
- Every repository gets the branch `dev` on GitHub by itself, after the first push to `main`
- `smia adopt` also adds the workflow that checks the code and gives out versions

### Bug fixes

- Making `dev` from `main`, or updating it from there, no longer gives out a version

## 0.4.0 The same look for every program

### New things

- `apps` in a project's `smia.toml` gives a Python program with windows the look of its style: colours, font, spacing, rounded buttons, cards and fields
- A style can say how programs look, in `[app]` and `[app.colors]`. Older styles work without it
- Websites and other languages get the same values from `style.css` and `style.json`

## 0.3.1 Changelog and formatting rules

### New things

- `smia changelog "Its name"` starts an entry in `CHANGELOG.md`, in smia and in every project
- `toolbox_version` in a project's `smia.toml` chooses its formatting rules. Projects without the line get the rules that their smia version names
- GitHub shows each entry with its version under Releases
- `smia check` reminds you of a missing entry, and of a MAJOR version when there are breaking changes

### Changes

- smia is also tested on macOS

## 0.3.0 Automatic versions

### New things

- GitHub gives out the versions after a merge to `dev` or `main`
- Projects are only offered versions from `main`

### Changes

- A failing check on `dev` is a warning, and stops nothing

## 0.2.0 Versions and more kinds

### New things

- Every project and every part has its own version
- Folders for 24 more kinds of files, such as SolidWorks, Affinity and KiCad

## 0.1.2 Tables and private styles

### Bug fixes

- The header of a table no longer covers the first row
- A project with a style that has no version uses the smia on the same computer

## 0.1.0 First version

### New things

- Start a repository, add parts to it, and update its shared files from `smia.toml`
