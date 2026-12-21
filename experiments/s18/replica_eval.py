"""Repeat CTM and GRU using seed 43. All files stay under replica/."""
import evaluate18 as e
from study18 import ROOT
e.ROOT=ROOT/'replica'
e.RUNS=e.ROOT/'runs'
e.ALL=('ctm','gru')
if __name__=='__main__':
    if '--pack' in e.sys.argv:
        e.package()
    rows=[r for k in e.ALL for step in e.MILESTONES for r in e.score(k,step)]
    e.write('fragments.csv',rows)
    e.write('test.csv',e.summarize(rows))
