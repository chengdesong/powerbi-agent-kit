"""Module entry point for `python -m pbi_kit`."""

from __future__ import annotations

import sys

from pbi_kit.cli import main

if __name__ == "__main__":
    sys.exit(main())
