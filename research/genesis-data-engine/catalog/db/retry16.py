from wasi16 import Runner,PILOT
import hashlib,json,tempfile,sys,re
from pathlib import Path
def run(archive,pilot):
    if hashlib.sha256(pilot.read_bytes()).hexdigest()!=PILOT:raise ValueError('pilot')
    with tempfile.TemporaryDirectory() as tmp:
        runner=Runner(archive,Path(tmp),fuel=6_000_000_000)
        runner.selftest()
        row=next(r for r in map(json.loads,pilot.read_text().splitlines()) if r['key']=='code:5015')
        src='\n'.join(re.findall(r'```python[ \t]*\n([\s\S]*?)```',row['answer']))
        print(json.dumps({row['key']:runner.evaluate(src,json.loads(row['tests']))}))
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
