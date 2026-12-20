"""Replay S3's confirmation set and test query dependence without retraining."""
import csv
from memory import examples,Memory,OUT
from parity import KINDS,SEEDS,S3,torch,checkpoint,network

@torch.no_grad()
def run():
    (_,v),(q,a)=examples(True,1)
    maj=(v.sum(1)>=2).long()[:,None].expand(-1,4)
    assert (maj==a.view(-1,4)).sum()==352
    x=torch.randint(2,(8192,64),generator=torch.Generator().manual_seed(773520)).float()*2-1
    y=(x.cumprod(1)<0).long()
    with open(S3/'confirmation.csv') as f:
        refs={(r['trained'],int(r['seed'])):int(r['exact']) for r in csv.DictReader(f)
              if (r['trained'],r['disabled']) in [('cmm','False'),('off','True')]}
    assert len(refs)==6
    with open('controls.csv','w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['kind','seed','ab_constant','mix_constant','s3_exact'])
        for k in KINDS:
            for s in SEEDS:
                counts=[]
                for order in ('ab','mix'):
                    m=Memory(k,s)
                    m.load_state_dict(torch.load(OUT/f'{k}-{s}-{order}-800.pt',weights_only=True,map_location='cpu'))
                    m.eval()
                    predictions=m(q)[:,0].argmax(-1).view(-1,4)
                    counts.append(int((predictions==predictions[:,:1]).all(1).sum()))
                model=network('stream',k,s)
                model.load_state_dict(torch.load(checkpoint(k,s),weights_only=True,map_location='cpu'))
                model.eval()
                p=torch.cat([model(b).flatten(1,2).argmax(-1) for b in x.split(256)])
                exact=int((p==y).all(1).sum())
                if (k,s) in refs:
                    assert exact==refs[k,s]
                w.writerow([k,s,*counts,exact])
if __name__=='__main__':
    run()
