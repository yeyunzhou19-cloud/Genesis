"""Secondary check: new initialization and a second matched window sequence."""
import study18 as s
from pathlib import Path
import sys
BASE=Path(__file__).resolve().parent
def run(k):
    s.SEED=43
    s.ROOT=BASE/'replica'
    s.fit(k)
if __name__=='__main__':
    (BASE/'replica'/'runs').mkdir(exist_ok=True,parents=True)
    with s.depth.get_context('fork').Pool(2) as pool:
        pool.map(run,['ctm','gru'])
