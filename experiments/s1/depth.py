"""Frozen checkpoints. Read out all ticks, verify original predictions."""
from pathlib import Path
import csv,sys,json,statistics
rows=[]
for arch in ('ctm','lstm'):
    for sid in ('42','43','44'):
        sys.argv=['run.py',arch,sid,'small']
        exec(compile(Path('run.py').read_text().split('start=time.monotonic()')[0],'run.py','exec'))
        model.load_state_dict(torch.load(tag+'.pt',weights_only=True,map_location='cpu'))
        model.eval()
        model.iterations=32
        with torch.inference_mode():
            outputs=[]
            for i in range(0,2048,128):
                logits=model(X[i:i+128])[0]
                assert torch.isfinite(logits).all()
                outputs.append(logits.reshape(128,16,2,32).argmax(2)==Y[i:i+128,:,None])
            hits=torch.cat(outputs)
        ref=json.loads(Path(tag+'.log').read_text().splitlines()[-1])
        assert hits[:,:,:8].float().mean((0,1)).tolist()==ref['tick']
        assert hits[:,:,7].all(1).sum().item()==ref['final_exact']
        for j in range(32):
            h=hits[:,:,j]
            rows.append(dict(model=arch,seed=sid,tick=j+1,accuracy=h.float().mean().item(),
                     last4=h[:,-4:].float().mean().item(),exact=h.all(1).sum().item()))
        print(tag,'verified',flush=True)
with open('depth.csv','w') as f:
    writer=csv.DictWriter(f,fieldnames=rows[0])
    writer.writeheader()
    writer.writerows(rows)
for arch in ('ctm','lstm'):
    for step in (1,4,8,16,32):
        subset=[r for r in rows if r['model']==arch and r['tick']==step]
        print(arch,step,*[round(statistics.mean(r[k] for r in subset)*100,3) for k in ('accuracy','last4')],[r['exact'] for r in subset])
