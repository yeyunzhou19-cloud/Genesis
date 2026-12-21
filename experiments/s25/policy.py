"""Online blank-step allocation. The caller passes input tokens only."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 's24'))
import evaluate24 as old
from train24 import s, torch, ev, FULL, base, variable

POLICIES = ('entropy', 'lowprob')
CONTROLS = ('random', 'alt12', 'alt21')


def step(model, token, state):
    if isinstance(model, s.Single):
        return model.cell(token, state)
    y, h = model.core(token[:, None], state[0].unsqueeze(0).contiguous())
    return y[:, 0], (h[0],)


def uncertainty(logits, policy):
    if policy == 'lowprob':
        return 1 - logits.softmax(-1).amax(-1)
    if policy == 'entropy':
        logp = logits.log_softmax(-1)
        return -(logp.exp()*logp).sum(-1)
    raise ValueError(policy)


@torch.no_grad()
def run(model, x, mode, table=None, fixed=None, collect=False):
    batch, length = x.shape
    online = mode in POLICIES
    if length != 64 or (online and table is None) or (not online and fixed is None):
        raise ValueError('Expected 64 inputs and a calibration table or a fixed schedule')
    emb = model.emb(x)
    if isinstance(model, s.Single):
        state = tuple(v.expand(batch, *v.shape[1:]) for v in model.cell.initialize_state())
    else:
        state = (emb.new_zeros(batch, model.core.hidden_size),)
    left = torch.full((batch,), length//2, dtype=torch.long)
    outputs, actions, first = [], [], []
    for i, token in enumerate(emb.unbind(1)):
        y, state = step(model, token, state)
        if online or collect:
            logits = model.head(y)
            if collect:
                first.append(logits)
        if online:
            score = uncertainty(logits, mode)
            choose = score >= table[i, left]
        else:
            choose = fixed[:, i] == 2
        idx = choose.nonzero(as_tuple=True)[0]
        if len(idx):
            # The extra update is executed only for selected rows.
            small = tuple(v.index_select(0, idx) for v in state)
            extra, updated = step(model, token.new_zeros(len(idx), token.size(1)), small)
            for v, u in zip(state, updated):
                v.index_copy_(0, idx, u)
            if online:
                logits = logits.index_copy(0, idx, model.head(extra))
            else:
                y = y.index_copy(0, idx, extra)
        outputs.append(logits if online else model.head(y))
        actions.append(choose)
        left -= choose.long()
    assert not left.any()
    return torch.stack(outputs, 1), torch.stack(actions, 1).long()+1, (torch.stack(first, 1) if collect else None)


def calibrate(model):
    """Estimate score quantiles under random scheduling on the validation book."""
    x = s.fragments(s.VAL, 32)[:, :-1]
    fixed = old.steps('random', s.VAL, len(x))
    first = run(model, x, 'random', fixed=fixed, collect=True)[2]
    tables = {}
    for name in POLICIES:
        scores = uncertainty(first, name).flatten().sort().values
        table = torch.full((64, 33), float('inf'))
        for i in range(64):
            remaining = 64-i
            for left in range(1, min(remaining, 32)+1):
                if left == remaining:
                    table[i, left] = -float('inf')
                else:
                    table[i, left] = scores[len(scores)*(remaining-left)//remaining]
        tables[name] = table
    return tables
