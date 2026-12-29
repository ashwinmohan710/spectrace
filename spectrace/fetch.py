"""Download the two NIST SP 800-53 revisions (public domain) into data/."""

import shutil
import urllib.request
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
BASE = "https://nvlpubs.nist.gov/nistpubs/SpecialPublications/"
AGENT = "Mozilla/5.0 (compatible; SpecTrace/1.0; +https://github.com/ashwinmohan710/spectrace)"


def fetch() -> None:
    DATA.mkdir(exist_ok=True)
    for rev in ("r4", "r5"):
        path = DATA / f"{rev}.pdf"
        if not path.exists():
            # NIST refuses the default Python user agent.
            request = urllib.request.Request(f"{BASE}NIST.SP.800-53{rev}.pdf", headers={"User-Agent": AGENT})
            partial = path.with_suffix(".part")
            with urllib.request.urlopen(request, timeout=120) as response, partial.open("wb") as out:
                shutil.copyfileobj(response, out)
            partial.rename(path)
            print("downloaded", path.name)


if __name__ == "__main__":
    fetch()
