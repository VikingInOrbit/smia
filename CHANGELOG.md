# Changelog

## Changelog and formatting rules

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
