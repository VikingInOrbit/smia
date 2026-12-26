# @TITLE@

Describe this project here: what it does and who it is for.

## Add a part

This needs [uv](https://docs.astral.sh/uv/). Each part gets a folder of its own:

```
uv run .smia/add.py python my_program
uv run .smia/add.py tex report
```

The kinds `python`, `c`, `platformio`, `stm32` and `tex` come with files to start from.
Others, such as `solidworks` or `web`, are only a folder so far. To see them all:
`uv run .smia/add.py --help`. The name `common` makes a `python`, `c` or `platformio`
part for code that the others share.

If you have installed the `smia` command, `smia add`, `check`, `format`, `build`,
`version` and `update` do the same as the lines on this page, from any folder in the project.

## Check the code

```
uv run .smia/check.py
```

This checks the Python code, the C code and the documents as strictly as the branch requires:

| Branch | Needs | If something is missing |
| --- | --- | --- |
| `main` | Tests, 90% coverage, documents that build, formatting and documentation | It fails, and GitHub stops the merge |
| `dev` | Tests, 80% coverage and documents that build | You get a warning, and nothing stops |
| Any other | Nothing | You see what `dev` would say |

C code needs CMake and a C compiler, and documents need XeLaTeX. Other kinds are
listed as not checked. Add `--level main` to see what `main` needs.

GitHub only stops a merge when `main` has a rule for it. Someone who owns the
repository sets it once, under Settings, Rules, Rulesets, New branch ruleset: make it
active, add `main` as the target branch, tick "Require status checks to pass" and add the
check named `check`. In a private repository this needs GitHub Pro, which is free for
students.

## Format the code

```
uv run .smia/format.py
uv run .smia/format.py --check
```

The first formats all the code. The second changes nothing, and fails if
something is not formatted.

## Build the documents

This needs XeLaTeX (MiKTeX or TeX Live):

```
uv run .smia/build.py
```

## Versions

This project has versions, and every part has its own. GitHub gives them out as
tags, such as `v0.2.0` for the project and `python/my_program/v0.3.1` for a part.
Only the parts that changed get a new one.

| Merge | Raises | Example |
| --- | --- | --- |
| A feature branch into `dev` | PATCH | `0.2.0` to `0.2.1`, a preview |
| `dev` into `main` | MINOR | `0.2.1` to `0.3.0` |
| `dev` into `main`, when you decide that it is a big step | MAJOR | `0.3.4` to `1.0.0` |
| An urgent fix straight into `main` | PATCH | `0.3.0` to `0.3.1` |

```
uv run .smia/version.py
uv run .smia/version.py project major
uv run .smia/version.py my_program major
```

The first shows every version. For a MAJOR version, run one of the others on `dev`
and commit, before the merge into `main`.

- The first push to `main` makes the branch `dev` on GitHub, if there is none. Get it with
  `git fetch` and `git switch dev`.
- On a pull request, look at the branch it goes to. GitHub suggests `main`, and that
  only gives a PATCH.
- Merge `dev` into `main` with "Create a merge commit". After a squash, Git no longer
  sees that `main` has the work, and the next merge gets conflicts.
- A preview from `dev` may have failed its checks. Use versions from `main` for real work.
- A published version never changes. If it is wrong, make a new one.
- The number in `VERSION` or `pyproject.toml` is the lowest that the next version
  from `main` can get. The tags say which versions there are.

### What changed

`CHANGELOG.md` says what is new in each version. Start an entry when you change
something, and fill it in:

```
uv run .smia/changelog.py "State machine"
```

It has the headings new things, bug fixes, changes and breaking changes. Leave the ones
you don't need empty, and say which part each point is about. Leave the number out too.
GitHub decides it when `dev` is merged into `main`, and shows the entry with its number
under Releases. The next time you start an entry, the older ones get their numbers in
the file.

The check reminds you if there is no entry, or if breaking changes may deserve a MAJOR
version. It never stops a merge.

## Change the settings

`smia.toml` holds the settings: the style and its version, the license and
where smia is. After changing one, set the repository up again:

```
uv run .smia/update.py
```

The files in `.smia` and `LICENSE` are made by smia, so don't edit them here.
