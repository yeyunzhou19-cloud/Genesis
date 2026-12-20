"""Post-hoc replication on fresh, unique 64-bit inputs. No retraining."""
import multiprocessing as mp
from measure import write
from train import Network,torch,OUT

@torch.no_grad()
def replicate(seed):
    bits=torch.randint(2,(8192,64),generator=torch.Generator().manual_seed(773520))
    assert torch.unique(bits,dim=0).size(0)==len(bits)
    x=bits.float()*2-1
    y=(x.cumprod(1)<0).long()
    rows=[]
    for kind,disable in [('cmm',False),('cmm',True),('off',True),('ctm',None)]:
        m=Network('stream',kind,seed)
        m.load_state_dict(torch.load(OUT/f'stream-{kind}-{seed}.pt',map_location='cpu',weights_only=True))
        m.eval()
        if disable is not None:
            m.cell.memory_updater.exclude_ltm_tokens=disable
        pred=torch.cat([m(b).flatten(1,2).argmax(-1) for b in x.split(256)])
        assert torch.equal(pred[:7],m(x[:7]).flatten(1,2).argmax(-1))
        hits=pred==y
        rows.append(dict(seed=seed,trained=kind,disabled=disable,n=len(x),
                     correct=int(hits.sum()),exact=int(hits.all(1).sum())))
    return rows

if __name__=='__main__':
    with mp.get_context('fork').Pool(3) as pool:
        write('confirmation.csv',sum(pool.map(replicate,[42,43,44]),[]))
