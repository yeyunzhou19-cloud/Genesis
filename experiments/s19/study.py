"""Matched target budgets on S18 training books, with two fresh evaluation books."""
import csv
import hashlib
import random
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
TEST = (25124, 25248)
L = 64
SEED = 42042


def read_books(folder, skip=()):
    for line in (folder / 'sources.sha256').read_text().splitlines():
        digest, path = line.split()
        book = int(Path(path).stem)
        if book in skip:
            continue
        raw = (folder / path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(path)
        text = raw.decode('utf-8-sig')
        yield book, ''.join(text[text.index('第一回'):text.index('*** END OF THE PROJECT')].split())


def schedule(train):
    # Final short windows retain all remaining targets. Sample within length
    # strata to keep the number of tokens and resets exactly matched.
    blocks = [(k, i, min(L, len(doc)-1-i)) for k, doc in train.items()
              for i in range(0, len(doc)-1, L)]
    random.Random(SEED).shuffle(blocks)
    groups = defaultdict(list)
    for block in blocks:
        groups[block[2]].append(block)
    rng = random.Random(SEED)
    return blocks, [rng.choice(groups[n]) for _, _, n in blocks]


def prefixes(seq, i):
    for size in range(1, min(i, 5)+1):
        if seq[i-size] == '\0':
            break
        yield seq[i-size:i]


def score(table, samples, vocab):
    base = np.full(len(vocab), .1)
    for c, count in table[''].items():
        base[ord(c)] += count
    base /= base.sum()
    for book, fragments in samples.items():
        cache = {}
        for j, seq in enumerate(fragments):
            known = correct = han = hits = 0
            bits = 0.
            for i, c in enumerate(seq[1:], 1):
                if not ord(c):
                    continue
                keys = tuple(prefixes(seq, i))
                if keys not in cache:
                    p = base.copy()
                    for key in keys:
                        hist = table.get(key)
                        if hist:
                            weight = 2 * len(hist)
                            p *= weight
                            p[list(map(ord, hist))] += list(hist.values())
                            p /= weight + sum(hist.values())
                    cache[keys] = (int(p.argmax()), p)
                guess, p = cache[keys]
                hit = guess == ord(c)
                known += 1
                correct += hit
                bits -= np.log2(p[ord(c)])
                if '一' <= vocab[ord(c)] <= '鿿':
                    han += 1
                    hits += hit
            yield dict(book=book, fragment=j, known=known, correct=correct,
                       han=han, hits=hits, bits=round(bits, 9))


def write(name, rows):
    with (ROOT / name).open('w', newline='') as f:
        out = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        out.writeheader()
        out.writerows(rows)


def run():
    docs = dict(read_books(ROOT.parent / 's18', (24032, 23950, 25327)))
    vocab = ['<unk>'] + [c for c, _ in Counter(''.join(docs.values())).most_common(1999)]
    ids = {c: chr(i) for i, c in enumerate(vocab)}

    def encode(doc):
        return ''.join(ids.get(c, '\0') for c in doc)

    train = {k: encode(doc) for k, doc in docs.items()}
    samples = {k: [encode(doc[i:i+L+1]) for i in (len(doc)*j//129 for j in range(1, 129))]
               for k, doc in read_books(ROOT)}
    assert tuple(samples) == TEST and set(train).isdisjoint(TEST)
    assert all(len(s) == L+1 for group in samples.values() for s in group)
    wanted = {key for group in samples.values() for s in group
              for i in range(1, len(s)) for key in prefixes(s, i)}
    total = sum(len(s)-1 for s in train.values())
    rows = []
    for mode, blocks in zip(('once', 'replacement'), schedule(train)):
        table = defaultdict(Counter)
        digest = hashlib.sha256()
        seen = set()
        distinct = 0
        for step, (k, start, n) in enumerate(blocks, 1):
            digest.update(f'{k},{start},{n}\n'.encode())
            if (k, start) not in seen:
                seen.add((k, start))
                distinct += n
            seq = train[k][start:start+n+1]
            table[''].update(seq[1:])
            for i, token in enumerate(seq[1:], 1):
                for key in prefixes(seq, i):
                    if key in wanted:
                        table[key][token] += 1
            if step in (20000, len(blocks)):
                targets = sum(table[''].values())
                if step == len(blocks):
                    assert targets == total and (mode != 'once' or distinct == total)
                print(mode, step, targets, distinct, flush=True)
                rows.extend(dict(mode=mode, blocks=step, targets=targets, distinct=distinct,
                                 digest=digest.hexdigest(), **r) for r in score(table, samples, vocab))
    write('fragments.csv', rows)


if __name__ == '__main__':
    run()
