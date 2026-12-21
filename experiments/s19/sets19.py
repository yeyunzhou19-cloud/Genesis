from study19 import *
NEW=27331
DOCS=(*TEST,NEW)
STEPS=(5000,12500,25156)
def fresh():
    digest,p=(ROOT/'source.sha256').read_text().split()
    raw=(ROOT/p).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==digest
    t=raw.decode('utf-8-sig')
    return ''.join(t[t.index('第一回'):t.index('*** END OF THE PROJECT')].split())
def examples(doc):
    t=fresh() if doc==NEW else BOOKS[doc]
    assert len(t)//129>64
    return [t[j:j+65] for j in (len(t)*i//129 for i in range(1,129))]
def test(doc):
    return torch.stack([encode(t) for t in examples(doc)]).unfold(1,L+1,L).reshape(-1,L+1)
def read(p):
    with (ROOT/p).open() as f:
        return list(csv.DictReader(f))
