"""Replay learned memory and recurrent readouts, including the extra ablation."""
import csv,hashlib
from pathlib import Path
from slots import Slots
from distribution import score
from fit import SEEDS,torch,examples
from evaluate import evaluate,summary
import overwrite

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

@torch.no_grad()
def check():
    original={p:digest(p) for p in ['scores.csv','summary.csv','overwrite.csv']}
    evaluate()
    summary()
    overwrite.run()
    overwrite.run(True)
    for p,h in original.items():
        assert digest(p)==h,p
    for full in [False,True]:
        path='distribution.csv' if full else 'slots.csv'
        with open(path) as f:
            records=list(csv.DictReader(f))
        assert len(records)==(30 if full else 60)
        for seed in SEEDS:
            m=Slots()
            file=f'extra/all-{seed}.pt' if full else f'runs/slots-{seed}.pt'
            m.load_state_dict(torch.load(file,map_location='cpu',weights_only=True))
            for r in records:
                if int(r['seed'])!=seed:
                    continue
                (_,v),(x,y)=examples(True,int(r['delay']))
                pred=m(x,bool(int(r['skip']))).argmax(-1).view(-1,4)
                h=pred==y.view(-1,4)
                assert [int(r[k]) for k in ('query','balanced','all_keys','constant')]==[
                    int(h.sum()),int(h[v.sum(1)==2].sum()),int(h.all(1).sum()),int((pred==pred[:,:1]).all(1).sum())]
    print('PASS: replayed recurrent and slot checkpoints, both overwrite tests')
if __name__=='__main__':
    check()
