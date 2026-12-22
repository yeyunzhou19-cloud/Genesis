"""Download the S34 source texts and check their bytes against the manifests."""

import hashlib
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def fetch(folder, manifest):
    for line in manifest.read_text(encoding="utf-8").splitlines():
        digest, path = line.split()
        target = folder / path
        n = target.stem
        url = f"https://www.gutenberg.org/cache/epub/{n}/pg{n}.txt"
        content = target.read_bytes() if target.exists() else urllib.request.urlopen(url, timeout=120).read()
        if hashlib.sha256(content).hexdigest() != digest:
            raise ValueError(f"{url} source changed; expected {digest}")
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_bytes(content)


if __name__ == "__main__":
    fetch(ROOT.parent / "s18", ROOT.parent / "s18/sources.sha256")
    fetch(ROOT.parent / "s19", ROOT.parent / "s19/sources.sha256")
    fetch(ROOT, ROOT / "sources.sha256")
    print("sources ok")
