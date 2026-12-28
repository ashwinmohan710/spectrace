"""Download the two NIST SP 800-53 revisions (public domain) into data/."""

import urllib.request
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
BASE = "https://nvlpubs.nist.gov/nistpubs/SpecialPublications/"


def fetch() -> None:
    DATA.mkdir(exist_ok=True)
    for rev in ("r4", "r5"):
        path = DATA / f"{rev}.pdf"
        if not path.exists():
            urllib.request.urlretrieve(f"{BASE}NIST.SP.800-53{rev}.pdf", path)
            print("downloaded", path.name)


if __name__ == "__main__":
    fetch()
