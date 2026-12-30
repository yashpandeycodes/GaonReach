"""CLI entrypoint for `python -m database.seed`."""

from __future__ import annotations

import sys

from database.seed.gis_importer import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
