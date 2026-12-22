"""Conservative selection of whole evidence blocks by declared origin."""

import torch


def select(reports, gains=None):
    """Map retained channel IDs to votes. Reserve the anchor origin.

    Reject inconsistent copies before applying any historical gain filter.
    Missing provenance cannot supply independent support.
    """
    groups = {}
    seen = set()
    for channel, origin, votes in reports:
        if channel in seen:
            raise ValueError("duplicate channel")
        seen.add(channel)
        if origin and origin != "anchor":
            groups.setdefault(origin, []).append((channel, votes))
    kept = {}
    for group in groups.values():
        first = group[0][1]
        if any(not torch.equal(first, v) for _, v in group[1:]):
            continue
        for channel, v in group:
            if gains is None or gains.get(channel, 0) > 0:
                kept[channel] = v
                break
    return kept
