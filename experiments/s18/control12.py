"""Same CTM and targets, reset every 12 positions inside each 64-token block."""
import study18 as s
from study18 import torch,F,L
class Short(s.Single):
    def forward(self,x):
        b=len(x)
        assert x.shape[1]==L
        # Six independent chunks per sample. No loss on right padding.
        short=F.pad(x,(0,8)).reshape(-1,12)
        return super().forward(short).view(b,72,-1)[:,:L]

def short_model(k):
    assert k=='ctm12'
    torch.manual_seed(s.SEED)
    return Short('ctm')

if __name__=='__main__':
    s.model=short_model
    s.fit('ctm12')
