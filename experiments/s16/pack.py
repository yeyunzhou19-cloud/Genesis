from pathlib import Path
import hashlib
ROOT=Path(__file__).resolve().parent
parts=[]
for f in sorted((ROOT/'runs').glob('*.pt')):
    data=f.read_bytes()
    size=512*1024
    parts.append(hashlib.sha256(data).hexdigest()+'  '+f.name)
    for i in range(0,len(data),size):
        Path(str(f)+'.'+str(i//size)).write_bytes(data[i:i+size])
(ROOT/'weights.sha256').write_text('\n'.join(parts)+'\n')
