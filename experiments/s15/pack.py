"""Split each archived snapshot into binary chunks and record a whole-file digest."""
from pathlib import Path
import hashlib
base=Path(__file__).resolve().parent
lines=[]
for tag in ('ctm','cmm','transformer'):
    for seed in (42,43):
        name=f'{tag}-{seed}.pt'
        data=(base/'runs'/name).read_bytes()
        lines.append(hashlib.sha256(data).hexdigest()+'  '+name)
        size=512*1024
        assert 3*size<len(data)<=4*size
        for i in range(4):
            (base/'runs'/f'{name}.{i}').write_bytes(data[i*size:(i+1)*size])
(base/'weights.sha256').write_text('\n'.join(lines)+'\n')
