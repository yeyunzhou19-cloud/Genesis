"""Fixed review pilot. Execute only in a fresh WASI instance per test."""
import ast,hashlib,json,os,re,sys,tempfile,threading,zipfile
from pathlib import Path
from collections import Counter
import wasmtime as w

URL='https://github.com/brettcannon/cpython-wasi-build/releases/download/v3.15.3/python-3.15.3-wasi_sdk-33.zip'
ZIP='5c16423350e8ea3fc91d197ba17a3bff79e3ff17e4378c8e47f8f69be277ae09'
PILOT='e95749454a64ffb08cf120991ca6265c1d31121e6515486d4ab97ef0066fdf15'
HARNESS="""
import sys
write=sys.stdout.write
solution=compile(src,'solution','exec')
results=[]
for idx,case in enumerate(cases):
    scope={'__name__':'candidate'}
    try:
        exec(solution,scope)
        exec(compile(case,'test','exec'),scope)
    except AssertionError: results.append('F')
    except FileNotFoundError: results.append('M')
    except BaseException: results.append('E')
    else: results.append('P')
write('\\nG16='+''.join(results)+'\\n')
"""

class Runner:
    def __init__(self,archive,root,fuel=2_000_000_000):
        if not 0 < fuel <= 6_000_000_000: raise ValueError("fuel")
        self.fuel=fuel
        if hashlib.sha256(archive.read_bytes()).hexdigest()!=ZIP:raise ValueError('runtime digest')
        with zipfile.ZipFile(archive) as z:z.extractall(root)
        self.lib=root/'lib'
        cfg=w.Config()
        cfg.consume_fuel=True
        cfg.epoch_interruption=True
        cfg.cranelift_opt_level='none'
        self.engine=w.Engine(cfg)
        self.module=w.Module.from_file(self.engine,str(root/'python.wasm'))
        self.linker=w.Linker(self.engine)
        self.linker.define_wasi()

    def run(self,script):
        buf=bytearray()
        def write(b):
            buf.extend(b[:max(0,8192-len(buf))])
            return len(b)
        with w.Store(self.engine) as store:
            wasi=w.WasiConfig()
            wasi.argv=['python','-B','-S','-s','-c',script]
            wasi.env=[('PYTHONHOME','/runtime'),('PYTHONHASHSEED','1')]
            wasi.preopen_dir(str(self.lib),'/runtime/lib',False)
            wasi.stdout_custom=write
            wasi.stderr_custom=write
            store.set_wasi(wasi)
            store.set_limits(memory_size=128*1024**2,instances=1,memories=1)
            store.set_fuel(self.fuel)
            store.set_epoch_deadline(1)
            timer=threading.Timer(4,self.engine.increment_epoch)
            timer.start()
            try:
                inst=self.linker.instantiate(store,self.module)
                inst.exports(store)['_start'](store)
            except w.ExitTrap as e:
                if e.code:return 'exit',bytes(buf)
            except w.Trap as trap:
                self.trap_code=str(trap.trap_code)
                return 'trap',bytes(buf)
            finally:
                timer.cancel()
                timer.join()
        return 'done',bytes(buf)

    def selftest(self):
        script="""import os
assert 'HOME' not in os.environ
for p,mode in [('/etc/passwd','r'),('/runtime/lib/forbidden','w'),('/tmp/x','w')]:
    try:open(p,mode)
    except OSError:pass
    else:raise AssertionError()
try:
    import socket
    socket.socket()
except (ImportError,AttributeError,OSError):pass
else:raise AssertionError()
try: bytearray(160*1024*1024)
except MemoryError:pass
else:raise AssertionError()
print('isolated')"""
        state,data=self.run(script)
        if state!='done' or b'isolated' not in data:raise ValueError((state,data[:600]))
        if self.run('while True: pass')[0]!='trap':raise ValueError('no limit')
        if self.evaluate('def f(): return 2',['assert f()==2','assert f()==3','assert g()'])!='PFE':
            raise ValueError('harness failed')

    def evaluate(self,src,tests):
        return ''.join(self.case(src,[t]) for t in tests)

    def case(self,src,tests):
        script=f'src={src!r}\ncases={tests!r}\n'+HARNESS
        state,data=self.run(script)
        if state!='done': return ('T' if state=='trap' else '?')*len(tests)
        result=re.findall(rb'\nG16=([PEFM]+)\n',data)
        if len(result)!=1 or len(result[0])!=len(tests):return '?'*len(tests)
        return result[0].decode()

def execute(archive,pilot,out):
    if hashlib.sha256(pilot.read_bytes()).hexdigest()!=PILOT:raise ValueError('pilot identity')
    rows=[json.loads(line) for line in pilot.read_text().splitlines()]
    counts=Counter()
    tests=Counter()
    with tempfile.TemporaryDirectory() as tmp:
        runner=Runner(archive,Path(tmp))
        runner.selftest()
        print('selftest ok',flush=True)
        with out.open('x') as f:
            for row in rows:
                if row['source']!='code':continue
                src='\n'.join(re.findall(r'```python[ \t]*\n([\s\S]*?)```',row['answer']))
                cases=json.loads(row['tests'])
                flags=runner.evaluate(src,cases)
                flags=''.join('N' if v=='P' and not any(isinstance(x,ast.Assert) for x in ast.walk(ast.parse(c))) else v for c,v in zip(cases,flags))
                status='check_failed' if 'F' in flags else 'unresolved' if set(flags)!={'P'} else 'all_pass'
                counts[status]+=1
                tests.update(flags)
                f.write(json.dumps(dict(key=row['key'],flags=flags,status=status))+'\n')
                f.flush()
    print(counts,tests)
if __name__=='__main__':
    os.umask(0o077)
    execute(*map(Path,sys.argv[1:]))
