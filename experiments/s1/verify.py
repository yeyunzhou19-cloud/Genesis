"""Reload each trained model on CPU and independently compare both accuracy metrics."""
import json,os,sys,torch
from pathlib import Path
for model_name in ['ctm','lstm']:
    for seed_id in ['42','43','44']:
        sys.argv=['run.py',model_name,seed_id,'small']
        setup=Path('run.py').read_text().split('start=time.monotonic()')[0]
        exec(compile(setup,'run.py','exec'))
        model.load_state_dict(torch.load(tag+'.pt',map_location='cpu',weights_only=True))
        model.eval()
        with torch.no_grad():
            results=[]
            for start in range(0,2048,128):
                p,c,_=model(X[start:start+128])
                pred=p.reshape(128,16,2,8).argmax(2)
                t=c[:,1].argmax(-1) if kind=='ctm' else -1
                results.append(pred[torch.arange(128),:,t]==Y[start:start+128])
            h=torch.cat(results)
            row=json.loads(Path(tag+'.log').read_text().splitlines()[-1])
            assert row['step']==1000 and row['exact']==h.all(1).sum().item()
            assert row['position']==h.float().mean().item()
            print('PASS',tag,row['exact'],row['position'])
