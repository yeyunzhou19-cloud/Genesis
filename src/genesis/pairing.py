"""Outcome-blind matching of proposed edits."""



def pair(a, b, pa, pb, limit=0.10):
    """Greedy closest first, with exact ranks and bounded log-probability gaps."""
    if limit < 0:
        raise ValueError("negative tolerance")
    ranks = (a[:, None, [1, 3]] == b[None, :, [1, 3]]).all(-1)
    dist = (a[:, None, [0, 2]] - b[None, :, [0, 2]]).abs().amax(-1)
    ok = ranks & (dist <= limit) & (pa[:, None] != pb[None, :])
    i, j = ok.nonzero(as_tuple=True)
    order = dist[i, j].argsort(stable=True)
    used = set()
    pairs = []
    for x, y in zip(i[order].tolist(), j[order].tolist(), strict=True):
        u, v = int(pa[x]), int(pb[y])
        if u not in used and v not in used:
            used.update([u, v])
            pairs.append((x, y))
    return pairs
