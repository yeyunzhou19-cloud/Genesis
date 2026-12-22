"""S28. Continue S27 to complete coverage."""

import hashlib, random, time, resource, sys
from collections import Counter
from pathlib import Path
import torch
from torch.nn import functional as F
from genesis.models import GRU
from genesis.training import checkpoint
from genesis.evaluation import save

ROOT = Path(__file__).resolve().parent
RUN = ROOT / "runs"
DIGEST = "d671f70db9dee3931c43b3d5c8023923d18072463ac0aff89946a49e9643be2b"


def books(name):
    folder = ROOT.parent / name
    for row in (folder / "sources.sha256").read_text(encoding="utf-8").splitlines():
        digest, file = row.split()
        raw = (folder / file).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(file)
        t = raw.decode("utf-8-sig")
        yield (
            int(Path(file).stem),
            "".join(t[t.index("第一回") : t.index("*** END OF THE PROJECT")].split()),
        )


def corpus():
    docs = {k: d for k, d in books("s18") if k not in (24032, 23950, 25327)}
    vocab = ["<unk>"] + [
        c for c, _ in Counter("".join(docs.values())).most_common(1999)
    ]
    return docs, vocab


FULL = "8dc33577a9ceb4a43eac31e736dcd7973eb8de5d057b400d3ef769630cced0db"


def stream(docs, vocab):
    ids = {c: i for i, c in enumerate(vocab)}
    blocks = [
        (k, i, min(64, len(doc) - 1 - i))
        for k, doc in docs.items()
        for i in range(0, len(doc) - 1, 64)
    ]
    random.Random(42042).shuffle(blocks)
    h = hashlib.sha256()
    data = torch.full((len(blocks), 65), -100, dtype=torch.long)
    for j, (k, i, n) in enumerate(blocks):
        h.update(f"{k},{i},{n}\n".encode())
        data[j, : n + 1] = torch.tensor([ids.get(c, 0) for c in docs[k][i : i + n + 1]])
        if j == 19999:
            assert (
                h.hexdigest() == DIGEST
                and int((data[:20000, 1:] != -100).sum()) == 1279793
            )
    assert h.hexdigest() == FULL and int((data[:, 1:] != -100).sum()) == 6439616
    return data


def train(width, resume):
    RUN.mkdir(exist_ok=True)
    torch.set_num_threads(2)
    torch.manual_seed(42)
    docs, vocab = corpus()
    batches = stream(docs, vocab).split(80)
    m = GRU(width=width)
    opt = torch.optim.AdamW(m.parameters(), lr=0.001)
    path = RUN / f"{width}.pt"
    trace = []
    elapsed = 0
    if resume or "--s27" in sys.argv:
        src = path if resume else ROOT.parent / "s27/runs" / path.name
        if not resume and path.exists():
            raise FileExistsError(path)
        state = torch.load(src, weights_only=True)
        assert (
            state["digest"] == (FULL if resume else DIGEST) and state["vocab"] == vocab
        )
        assert all(
            int(v["step"]) == len(state["trace"])
            for v in state["optimizer"]["state"].values()
        )
        if not resume:
            assert len(state["trace"]) == 250
            folder = ROOT.parent / "s27"
            name = f"gru-{width}.pt"
            raw = b"".join(
                p.read_bytes() for p in sorted((folder / "weights").glob(name + ".*"))
            )
            assert (
                f"{hashlib.sha256(raw).hexdigest()}  {name}"
                in (folder / "weights.sha256").read_text().splitlines()
            )
            import io

            ref = torch.load(io.BytesIO(raw), weights_only=True)
            assert all(torch.equal(v, ref[k]) for k, v in state["model"].items())
        print("Verified checkpoint", src, len(state["trace"]), flush=True)
        m.load_state_dict(state["model"])
        opt.load_state_dict(state["optimizer"])
        torch.set_rng_state(state["rng"])
        trace = state["trace"]
        elapsed = trace[-1]["seconds"]
    elif path.exists():
        raise FileExistsError("Pass --resume or choose a clean copy")
    start = time.perf_counter()
    for step, b in enumerate(batches, 1):
        if step <= len(trace):
            continue
        opt.zero_grad(set_to_none=True)
        loss = F.cross_entropy(
            m(b[:, :-1].clamp_min(0)).flatten(0, 1), b[:, 1:].flatten()
        )
        loss.backward()
        torch.nn.utils.clip_grad_norm_(m.parameters(), 1, error_if_nonfinite=True)
        opt.step()
        trace.append(
            dict(
                step=step,
                loss=loss.item(),
                seconds=elapsed + time.perf_counter() - start,
                peak_kib=resource.getrusage(0).ru_maxrss,
            )
        )
        if step % 25 == 0 or step == 1 or step == len(batches):
            print(width, trace[-1], flush=True)
            checkpoint(
                path,
                dict(
                    model=m.state_dict(),
                    optimizer=opt.state_dict(),
                    rng=torch.get_rng_state(),
                    digest=FULL,
                    vocab=vocab,
                    trace=trace,
                ),
            )
    save(ROOT / f"train-{width}.csv", trace)
    torch.save(m.state_dict(), RUN / f"gru-{width}.pt")


if __name__ == "__main__":
    train(int(sys.argv[1]), "--resume" in sys.argv)
