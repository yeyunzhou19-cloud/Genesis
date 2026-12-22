"""Review a fixed draft against successive, disjoint blocks of evidence."""

import torch
from .revision import propose, decide


@torch.no_grad()
def review(probs, reports, policy):
    """Return immediate decisions and decisions requiring consecutive agreement.

    A repeated source is ignored. The initial round matches S30. Later changes
    (including rollbacks) require the same recommendation twice in a row.
    """
    total = torch.zeros_like(probs)
    seen = set()
    history = []
    for source, votes in reports:
        if source in seen:
            continue
        if (
            votes.shape != probs.shape
            or not torch.isfinite(votes).all()
            or (votes < 0).any()
        ):
            raise ValueError("Invalid evidence")
        seen.add(source)
        total += votes
        draft, alt, features = propose(probs, total)
        recommendation = decide(draft, alt, policy(features))
        if not history:
            guarded = recommendation
        else:
            previous, accepted = history[-1]
            guarded = torch.where(recommendation == previous, recommendation, accepted)
        history.append((recommendation, guarded))
    if not history:
        raise ValueError("No evidence sources")
    return history


@torch.no_grad()
def corroborate(probs, reports, policy):
    """Require a new proposal to be supported by two different evidence blocks."""
    seen = set()
    sources = []
    for key, votes in reports:
        if key not in seen:
            sources.append((key, votes))
            seen.add(key)
    history = review(probs, sources, policy)
    first = history[0][0]
    final = history[-1][0]
    support = sum(
        (votes.gather(1, final[:, None]).flatten() > 0).long() for _, votes in sources
    )
    return torch.where(support >= 2, final, first)
