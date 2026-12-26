# /// script
# requires-python = ">=3.11"
# ///
"""Add a part to this repository, in a folder of its own.

    uv run .smia/add.py python assignment_1
    uv run .smia/add.py tex report

Run it with --help to see every kind. It never changes a part that exists.
"""

import sys
from pathlib import Path

sys.dont_write_bytecode = True  # Keeps a cache folder out of .smia.

from update import run_smia

if __name__ == "__main__":
    sys.exit(run_smia(Path(__file__).resolve().parent.parent, "add", sys.argv[1:]))
