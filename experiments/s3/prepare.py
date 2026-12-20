"""Stage only the four verified upstream files from an existing local checkout."""
from pathlib import Path
import hashlib,sys
root=Path(sys.argv[1])
for line in Path('deps.sha256').read_text().splitlines():
    digest,name=line.split()
    content=(root/name).read_text().rstrip().encode()+b'\n'
    if hashlib.sha256(content).hexdigest()!=digest:
        raise ValueError('Unrecognized upstream file: '+name)
    dest=Path('deps')/name
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists() and dest.read_bytes()!=content:
        raise FileExistsError(dest)
    dest.write_bytes(content)
