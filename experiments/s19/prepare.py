from pathlib import Path
import hashlib,urllib.request
root=Path(__file__).resolve().parent
digest,p=(root/'source.sha256').read_text().split()
target=root/p
target.parent.mkdir(exist_ok=True)
if not target.exists():
    raw=urllib.request.urlopen('https://www.gutenberg.org/cache/epub/27331/pg27331.txt',timeout=90).read()
    assert hashlib.sha256(raw).hexdigest()==digest
    target.write_bytes(raw)
assert hashlib.sha256(target.read_bytes()).hexdigest()==digest
