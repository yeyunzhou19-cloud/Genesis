"""Additional checks in the same isolated runtime. Never replace original results."""
from wasi16 import Runner,PILOT
from pathlib import Path
import tempfile,sys,re,json,hashlib

CAPTURE="""
import io,sys
buf=io.StringIO()
sys.stdout=buf
"""
EXTRA={
'code:14188':CAPTURE+"""
p=Playlist('trial')
p.add_song({'title':'Jun','artist':'Lan','duration':7})
p.play_song('Jun')
assert all(x in buf.getvalue() for x in ('Jun','Lan','7'))
assert p.total_duration==7
""",
'code:20706':CAPTURE+"""
a=Employee('Rin',32,'Studio')
b=Employee('Lin',14,'Shop')
Employee.update_company_name('Project Blue')
a.display_info()
b.display_info()
assert buf.getvalue().count('Project Blue')==2
assert all(x in buf.getvalue() for x in ('Rin','32','Studio','Lin','14','Shop'))
""",
'code:5015':CAPTURE+"""
import builtins
sys.argv=['grades','scores.csv']
def fake(name,*args,**kwargs):
    assert name=='scores.csv'
    return io.StringIO('Student ID,Student Name,Grade\\n1,Rin,88\\n2,Lin,70\\n')
builtins.open=fake
main()
assert all(x in buf.getvalue() for x in ('79.00','88.00','Rin'))
""",
'code:14865':CAPTURE+"""
import builtins
class Sink(io.StringIO):
    def close(self): pass
result=Sink()
def fake(name,mode='r',**kwargs):
    if mode=='r' and name=='scores.csv':
        return io.StringIO('Name,ID,Grade\\nRin,701,B+\\nLin,702,A\\n')
    assert mode=='w' and name=='students.html'
    return result
builtins.open=fake
generate_html_from_csv('scores.csv')
assert all(x in result.getvalue() for x in ('<table','Rin','701','B+','Lin','702','A','</table>'))
"""}

def run(archive,pilot):
    if hashlib.sha256(pilot.read_bytes()).hexdigest()!=PILOT:raise ValueError('pilot')
    results={}
    with tempfile.TemporaryDirectory() as tmp:
        runner=Runner(archive,Path(tmp))
        runner.selftest()
        for r in map(json.loads,pilot.read_text().splitlines()):
            if r['key'] in EXTRA:
                src='\n'.join(re.findall(r'```python[ \t]*\n([\s\S]*?)```',r['answer']))
                results[r['key']]=runner.evaluate(src,[EXTRA[r['key']]])
    print(json.dumps(results))
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
