"""Download, parse and index both revisions: python -m spectrace.ingest"""

from .corpus import UNITS, build_units
from .fetch import fetch
from .search import build_index

if __name__ == "__main__":
    fetch()
    if not UNITS.exists():
        build_units()
    build_index()
