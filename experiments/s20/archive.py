"""Store full-precision snapshots in 512 KiB parts as in S18."""
import hashlib
import sys
from train20 import ROOT, RUNS, MODES, POINTS
from evaluate import KINDS

CHUNK = 512 * 1024
PARTS = ROOT / 'weights'
NAMES = [f'{k}-{m}-{n}.pt' for k in KINDS for m in MODES for n in POINTS]


def pack():
    PARTS.mkdir(exist_ok=False)
    for name in NAMES:
        raw = (RUNS / name).read_bytes()
        for i in range(0, len(raw), CHUNK):
            (PARTS / f'{name}.{i//CHUNK:03d}').write_bytes(raw[i:i+CHUNK])
        print(hashlib.sha256(raw).hexdigest(), name, sep='  ')


def restore():
    RUNS.mkdir(exist_ok=True)
    hashes = {name: digest for digest, name in (
        line.split() for line in (ROOT / 'weights.sha256').read_text().splitlines())}
    for name in NAMES:
        raw = b''.join(p.read_bytes() for p in sorted(PARTS.glob(name+'.*')))
        if hashlib.sha256(raw).hexdigest() != hashes[name]:
            raise ValueError(name)
        path = RUNS / name
        if path.exists():
            if path.read_bytes() != raw:
                raise FileExistsError(path)
        else:
            path.write_bytes(raw)


if __name__ == '__main__':
    if sys.argv[1:] == ['pack']:
        pack()
    elif sys.argv[1:] == ['restore']:
        restore()
    else:
        raise SystemExit('usage: python archive.py pack|restore')
