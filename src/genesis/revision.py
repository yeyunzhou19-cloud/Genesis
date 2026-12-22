"""Bounded revision: compare a draft and one evidence-backed alternative."""

import torch
from torch import nn


def network():
    return nn.Sequential(nn.Linear(6, 16), nn.Tanh(), nn.Linear(16, 1), nn.Flatten(0))


def propose(probs, memory):
    """Only a positive memory vote can introduce a new candidate."""
    draft = probs.argmax(-1)
    counts = memory.sum(-1, keepdim=True)
    memory = memory / counts.clamp_min(1)
    mixed = 0.65 * probs + 0.35 * memory
    candidate = mixed.argmax(-1)
    valid = (candidate != draft) & (candidate != 0) & (memory.amax(-1) > 0)
    candidate = torch.where(valid, candidate, draft)

    def at(p, i):
        return p.gather(1, i[:, None]).flatten()

    features = torch.stack(
        [
            at(probs, draft),
            at(probs, candidate),
            at(memory, draft),
            at(memory, candidate),
            counts.flatten().log1p(),
            (memory > 0).sum(-1).float().log1p(),
        ],
        1,
    )
    return draft, candidate, features


def decide(draft, candidate, score, threshold=0.0):
    """Keep ties. Untrusted suggestions have no authority to edit."""
    return torch.where((score > threshold) & (candidate != 0), candidate, draft)


def train_critic(x, gain):
    model = network()
    opt = torch.optim.Adam(model.parameters(), lr=0.02)
    for _ in range(120):
        loss = (model(x) - gain).square().mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
    return model.eval().requires_grad_(False)


def train_policy(x, critic):
    """Exact two-action contextual-bandit objective, with a conservative prior."""
    reward = critic(x).detach().clamp(-1, 1)
    policy = network()
    opt = torch.optim.Adam(policy.parameters(), lr=0.02)
    for _ in range(100):
        logits = policy(x)
        p = logits.sigmoid()
        # KL(Bernoulli(p) || Bernoulli(0.5)).
        kl = p * logits - nn.functional.softplus(logits) + 0.69314718056
        loss = (0.03 * kl - p * reward).mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
    return policy.eval()


def source_votes(probs, reports):
    """One vote per authenticated source per position. Conflicting sources abstain."""
    votes = torch.zeros_like(probs)
    seen = {}
    for source, tokens in reports:
        if tokens.shape != probs.shape[:1] or tokens.dtype != torch.long:
            raise ValueError("Expected one token per row")
        if ((tokens < 0) | (tokens >= probs.size(1))).any():
            raise ValueError("Invalid token")
        prior = seen.get(source, tokens)
        seen[source] = torch.where(prior == tokens, tokens, 0)
    for tokens in seen.values():
        votes.scatter_add_(1, tokens[:, None], (tokens != 0).to(probs.dtype)[:, None])
    return votes
