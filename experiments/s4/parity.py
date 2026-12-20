"""S3 training recipe with two additional seeds and a width-matched baseline."""
from pathlib import Path
import sys
import multiprocessing as mp
S3=Path(__file__).resolve().parent.parent/'s3'
sys.path.insert(0,str(S3))
import train as s3
from train import torch,nn
SEEDS=range(42,47)
KINDS=('cmm','off','wide')
Original=s3.Network
class Wide(Original):
    def __init__(self,mode,kind,seed):
        nn.Module.__init__(self)
        torch.manual_seed(seed)
        self.width=2
        self.cell=s3.ContinuousThoughtMachine(d_input=2,d_model=63,memory_length=4,dropout=0.)
        self.head=nn.Linear(63,4)
        with torch.no_grad():
            self(torch.ones(2,16))

def network(mode,kind,seed):
    return (Wide if kind=='wide' else Original)(mode,kind,seed)

def fit(job):
    s3.Network=network
    s3.train(job)

def checkpoint(k,s):
    return (S3 if k!='wide' and s<45 else Path('.'))/'runs'/f'stream-{k}-{s}.pt'

if __name__=='__main__':
    Path('runs').mkdir(exist_ok=True)
    jobs=[('stream',k,s) for k in KINDS for s in SEEDS if k=='wide' or s>=45]
    with mp.get_context('fork').Pool(7) as pool:
        pool.map(fit,jobs,chunksize=1)
