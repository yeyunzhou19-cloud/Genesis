"""Stage the pinned upstream cell modules outside the distributable package."""

import hashlib
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
REV = "2bdb6a4d9720aa5014cdb13fc9edcea701952fc7"
for line in (
    (ROOT / "experiments/s3/deps.sha256").read_text(encoding="utf-8").splitlines()
):
    digest, name = line.split()
    if Path(name).parent != Path("models/cells"):
        raise ValueError(name)
    target = ROOT / "runs/upstream" / name
    if target.exists():
        data = target.read_bytes()
    else:
        url = f"https://raw.githubusercontent.com/SakanaAI/continuous-memory-machines/{REV}/{name}"
        with urlopen(url, timeout=60) as response:
            data = (
                response.read().decode("utf-8").replace("\r\n", "\n").rstrip().encode()
                + b"\n"
            )
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected contents for {name}")
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
