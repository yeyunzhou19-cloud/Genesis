"""Port S14's staged update and delayed audit to multi-class suffix counts."""
from depth import ROOT,sys,torch,V,Counter
sys.path.insert(0,str(ROOT.parent/'s14'))
from pipeline import Memory,LAG
from collections import defaultdict

def contexts(seq,i):
    for k in range(min(i,5),1,-1):
        key=tuple(seq[i-k:i])
        if 0 not in key:
            yield key

class TextMemory(Memory):
    """One document. A counter entry has an exact (suffix, character) address."""
    def __init__(self,length,mode):
        super().__init__(torch.zeros((1,8*length),dtype=torch.long),mode)
        self.keys={}
        self.index=defaultdict(dict)
        self.counters=defaultdict(Counter)
        self.retracted=0

    def slot(self,key,ch):
        if ch not in self.index[key]:
            self.index[key][ch]=len(self.keys)
            self.keys[key,ch]=len(self.keys)
        return self.index[key][ch]

    def add(self,keys,ch):
        idx=torch.tensor([[self.slot(k,ch) for k in keys]])
        now=self.store.value[0,idx[0]].unsqueeze(0)
        self.store.promote(self.store.stage(idx,now+1,torch.ones_like(now,dtype=torch.bool)))
        for k in keys:
            self.counters[k][ch]+=1

    def observe(self,i,keys,observed,verified):
        if not keys or not observed:
            return
        if self.mode!='wait':
            self.add(keys,observed)
        if self.mode in ('wait','repair'):
            self.queue[i+LAG]=(keys,observed,verified)

    def resolve(self,i):
        if i not in self.queue:
            return
        keys,old,new=self.queue.pop(i)
        if self.mode=='repair':
            if old==new:
                return
            # Retract just this event, never overwrite a later observation.
            idx=torch.tensor([[self.slot(k,old) for k in keys]])
            now=self.store.value[0,idx[0]].unsqueeze(0)
            assert (now>0).all()
            self.store.promote(self.store.stage(idx,now-1,torch.ones_like(now,dtype=torch.bool)))
            self.retracted+=1
            for k in keys:
                self.counters[k][old]-=1
                if not self.counters[k][old]:
                    del self.counters[k][old]
        self.add(keys,new)

    def read(self,keys):
        return next((self.counters[k] for k in keys if self.counters.get(k)),None)

    def check(self):
        for (k,ch),slot in self.keys.items():
            assert self.counters[k][ch]==int(self.store.value[0,slot])

def cache(seq,mode,mask):
    mem=TextMemory(len(seq),mode)
    result=torch.zeros(len(seq)-1,V)
    for i in range(1,len(seq)):
        mem.resolve(i)
        keys=list(contexts(seq,i))
        hist=mem.read(keys)
        if hist:
            total=sum(hist.values())
            for ch,n in hist.items():
                result[i-1,ch]=n/total
        # Only after predicting the next character does that character become visible.
        observed=seq[i]
        if observed and mask[i] and mode!='clean':
            observed=observed%(V-1)+1
        mem.observe(i,keys,observed,seq[i])
    mem.check()
    return result,mem.retracted
