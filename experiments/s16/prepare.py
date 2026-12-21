"""Download original UTF-8 source texts. Check bytes before use."""
import hashlib, urllib.request
from pathlib import Path
p=Path(__file__).resolve().parent
(p/'data').mkdir(exist_ok=True)
for line in (p/'sources.sha256').read_text().splitlines():
    digest,path=line.split()
    target=p/path
    n=target.stem
    url=f'https://www.gutenberg.org/cache/epub/{n}/pg{n}.txt'
    content=target.read_bytes() if target.exists() else urllib.request.urlopen(url,timeout=90).read()
    if hashlib.sha256(content).hexdigest()!=digest:
        raise ValueError(f'{url} source changed; expected {digest}')
    if not target.exists():
        target.write_bytes(content)
