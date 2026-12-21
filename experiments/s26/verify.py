"""Check aggregate scores, audit recovery and retention from archived rows."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(name):
    with (ROOT / name).open() as f:
        return list(csv.DictReader(f))


def verify():
    groups = {}
    for r in read('fragments.csv'):
        key = r['kind'], r['first'], r['stage'], r['book'], r['mode']
        g = groups.setdefault(key, [])
        assert int(r['fragment']) == len(g)
        g.append(tuple(float(r[k]) for k in ('known','correct','han','hits','bits','matched')))
    assert len(groups) == 96 and all(len(g)==128 for g in groups.values())
    for (kind, first, stage, book, mode), rows in groups.items():
        if mode == 'split':
            assert rows == groups[kind,first,stage,book,'corrected']
            if stage == '1':
                assert rows == groups[kind,first,'2',book,'split']
    pooled = read('pooled.csv')
    assert len(pooled) == 32
    for r in pooled:
        rows = [a for b in ('25124','25248') for a in groups[r['kind'],r['first'],'2',b,r['mode']]]
        n,c,h,k,bits,_ = map(sum,zip(*rows))
        assert h == int(r['han']) == 13171 and k == int(r['hits'])
        for key, value in [('known_pct',100*c/n),('han_pct',100*k/h),('bpc',bits/n)]:
            assert abs(float(r[key])-value) < 0.00000051
    print('96 groups verified, including delayed correction and retention')


if __name__ == '__main__':
    verify()
