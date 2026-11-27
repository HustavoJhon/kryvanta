"""``python -m kryvanta`` runs the API server (same as ``kryvanta serve``)."""

from __future__ import annotations

import sys

from kryvanta.cli import main

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["serve"]))
