# /// script
# requires-python = ">=3.11"
# ///
"""Add an entry to CHANGELOG.md, and number the entries that are published.

    uv run .smia/changelog.py "State machine"
    uv run .smia/changelog.py

The first adds an empty entry with that name at the top. Fill in what changed,
and say which part it is about. Leave the number out: it is decided when dev is
merged to main, and GitHub then shows the entry with its number under Releases.

Both write the number on older entries, from the tags on this computer. To get
the newest: git fetch --tags
"""

import argparse
import os
import re
import sys
from collections import Counter

sys.dont_write_bytecode = True  # Keeps a cache folder out of .smia.

from version import PROJECT, REPOSITORY, all_versions, git, main_branch, newest, numbers

CHANGELOG = "CHANGELOG.md"
SECTIONS = ("New things", "Bug fixes", "Changes", "Breaking changes")
ENTRY = re.compile(r"^## +(?:v?(?P<number>\d+\.\d+\.\d+)(?: +|$))?(?P<name>.*?) *$", re.MULTILINE)
SECTION = re.compile(r"^### +(.+?) *$", re.MULTILINE)


class Entry:
    """One entry of the changelog, and which one of those with the same name it is."""

    def __init__(self, match: re.Match, body: str, count: int) -> None:
        """Keep what the heading says and the text below it."""
        self.start, self.name, self.number = match.start(), match["name"], match["number"]
        self.key, self.count = self.name.lower(), count
        parts = SECTION.split(body)
        self.sections = [("", parts[0]), *zip(parts[1::2], parts[2::2], strict=True)]

    def written(self) -> list[tuple[str, str]]:
        """Return the sections that have more than an empty point."""
        return [(title, text.strip()) for title, text in self.sections if text.strip(" \r\n-*")]

    def breaks(self) -> bool:
        """Tell whether something is written under breaking changes."""
        return any("breaking" in title.lower() for title, _ in self.written())

    def text(self) -> str:
        """Return the entry without its heading and its empty sections."""
        return "\n\n".join(
            f"### {title}\n\n{text}" if title else text for title, text in self.written()
        )


def read_entries(text: str) -> list[Entry]:
    """Return the entries, with the newest first. A template at the end is not one."""
    text = re.split(r"^# +template\b", text, maxsplit=1, flags=re.MULTILINE | re.IGNORECASE)[0]
    matches = list(ENTRY.finditer(text))
    seen: Counter[str] = Counter()
    entries, end = [], len(text)
    # The oldest is counted first, so the count stays the same when newer ones are added.
    for match in reversed(matches):
        seen[match["name"].lower()] += 1
        entries.append(Entry(match, text[match.end() : end], seen[match["name"].lower()]))
        end = match.start()
    return entries[::-1]


def names_at(commit: str) -> Counter[str]:
    """Return how many entries there are of each name, as the changelog was in a commit."""
    text = git("show", f"{commit}:{CHANGELOG}", needed=False)
    return Counter(entry.key for entry in read_entries(text))


def new_entries(since: str | None) -> list[Entry]:
    """Return the entries that were written after a commit."""
    path = REPOSITORY / CHANGELOG
    if not path.is_file():
        return []
    known = names_at(since) if since else Counter()
    entries = read_entries(path.read_text(encoding="utf-8-sig"))
    return [entry for entry in entries if not entry.number and entry.count > known[entry.key]]


def releases() -> list[tuple[str, str]]:
    """Return the versions from main, with their commits. The oldest is first."""
    branch = main_branch()
    if branch is None:
        return []
    found = [
        (version, commit)
        for commit in git("rev-list", "--first-parent", branch).splitlines()
        if (version := newest(PROJECT, "--points-at", commit))
    ]
    return found[::-1]


def add_numbers(text: str) -> str:
    """Write the version on each published entry that has no number yet."""
    waiting = [entry for entry in read_entries(text) if not entry.number]
    chosen: dict[int, str] = {}
    for version, commit in releases() if waiting else []:
        known = names_at(commit)
        for entry in waiting:
            if entry.count <= known[entry.key]:
                chosen.setdefault(entry.start, version)
    for start, version in sorted(chosen.items(), reverse=True):
        text = f"{text[:start]}## {version} {text[start:].removeprefix('##').lstrip(' ')}"
    return text


def add_entry(text: str, name: str) -> str:
    """Put an empty entry above the others."""
    sections = "".join(f"\n### {section}\n\n-\n" for section in SECTIONS)
    entry = f"## {name}\n{sections}\n"
    first = ENTRY.search(text)
    if first:
        return f"{text[: first.start()]}{entry}{text[first.start() :]}"
    return f"{text.rstrip() or '# Changelog'}\n\n{entry.rstrip()}\n"


def reminder() -> str | None:
    """Return what to think of before the next version. It never stops a merge."""
    published = releases()
    if not published:
        return None
    version, commit = published[-1]
    if not git("diff", "--name-only", commit, "HEAD"):
        return None
    entries = [entry for entry in new_entries(commit) if entry.written()]
    if not entries:
        return (
            f"{CHANGELOG} says nothing about what changed after {version}. "
            'Start an entry with: smia changelog "Its name"'
        )
    in_file = all_versions()[PROJECT][1]
    planned = re.fullmatch(r"\d+\.\d+\.\d+", in_file) and numbers(in_file)[0] > numbers(version)[0]
    if not planned and any(entry.breaks() for entry in entries):
        return (
            f"{CHANGELOG} has breaking changes. If old users have to change something, "
            "consider a major version: smia version project major"
        )
    return None


def remind() -> None:
    """Show the reminder, on GitHub also on the run's page."""
    if text := reminder():
        print(f"\nREMINDER: {text}")
        if "GITHUB_ACTIONS" in os.environ:
            print(f"::warning title=Changelog::{text}")


def main() -> None:
    """Add an entry if there is a name, and number the older ones."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("name", nargs="*", help="what to call the next version")
    parser.add_argument("--check", action="store_true", help="only remind of what is missing")
    options = parser.parse_args()
    if options.check:
        remind()
        return
    path, name = REPOSITORY / CHANGELOG, " ".join(" ".join(options.name).split())
    old = path.read_bytes().decode("utf-8-sig") if path.is_file() else ""
    text = add_numbers(old.replace("\r\n", "\n"))
    if name:
        text = add_entry(text, name)
    if "\r\n" in old:
        text = text.replace("\n", "\r\n")
    if text == old:
        print(f"{CHANGELOG} has nothing new to number.")
        return
    path.write_bytes(text.encode())
    print(f"Added '{name}' to {CHANGELOG}. Fill in what changed." if name else "Added the numbers.")


if __name__ == "__main__":
    main()
