"""Controlled interventions preserving vote multiplicities."""

import torch


def redirect(votes, target):
    values, indices = votes.topk(2, 1)
    unique = values[:, 0:1] > values[:, 1:2]
    top = indices[:, :1]
    dest = torch.where(unique, target, top)
    return votes.scatter(1, top, votes.gather(1, dest)).scatter(1, dest, values[:, :1])


def variants(p, left, right):
    second, third = p.topk(3, 1).indices[:, 1:].split(1, 1)
    same = left.argmax(1, keepdim=True) == right.argmax(1, keepdim=True)
    a = redirect(left, second)
    return [
        ("clean", left, right),
        ("copy", a, redirect(right, second)),
        ("matched", a, redirect(right, torch.where(same, second, third))),
    ]
