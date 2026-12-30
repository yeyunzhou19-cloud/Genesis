"""Generate a fresh verification log for the live local snapshot."""
import hashlib,os
from pathlib import Path
from base_route import weights,MANIFEST,verify_manifest
import json

root=Path(os.environ['BASE_PATH'])
core=Path(os.environ['GENESIS_CORE'])
weights(root,core)
for f in verify_manifest(json.loads((core/MANIFEST).read_text())):
    print(f['path'],f['lfs_sha256'] or f['git_oid'])
print('verified')
