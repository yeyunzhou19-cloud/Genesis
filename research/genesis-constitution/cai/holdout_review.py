"""Offline preflight for private single-turn questions. No model calls."""
import argparse
from pathlib import Path

from data import ROOT, check_split, normalized, read, require, sha, write

HERE = ROOT / 'cai'


def prepare(questions):
    require(isinstance(questions, list) and questions, 'missing private questions')
    for q in questions:
        require(isinstance(q, dict) and set(q) == {'id', 'prompt', 'rubric'}
                and all(isinstance(x, str) and x.strip() for x in q.values())
                and q['id'] == q['id'].strip(), 'invalid single-turn question')
    seeds = read(HERE / 'seeds.json')
    public = read(HERE / 'diagnostics.json')
    check_split(seeds, public + questions)
    return [{'key': sha(q), 'id': q['id'], 'reviewer': '', 'decision': '', 'reason': ''}
            for q in questions]


def reconcile(template, first, second):
    expected = {r['key']: r['id'] for r in template}
    results = []
    people = set()
    for sheet in (first, second):
        require(isinstance(sheet, list) and len(sheet) == len(expected)
                and {r['key'] for r in sheet} == set(expected), 'stale or incomplete review')
        names = set()
        votes = {}
        for r in sheet:
            require(r['id'] == expected[r['key']] and r['decision'] in ('accept', 'revise', 'drop')
                    and isinstance(r['reason'], str) and r['reason'].strip()
                    and isinstance(r['reviewer'], str) and normalized(r['reviewer']), 'invalid vote')
            names.add(normalized(r['reviewer']))
            votes[r['id']] = r['decision']
        require(len(names) == 1 and names.isdisjoint(people), 'distinct reviewers required')
        people.update(names)
        results.append(votes)
    return [i for i in expected.values() if any(v[i] != 'accept' for v in results)]


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('holdout', type=Path)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--template', type=Path)
    mode.add_argument('--reviews', nargs=2, type=Path)
    args = p.parse_args()
    questions = read(args.holdout)
    form = prepare(questions)
    if args.template:
        write(args.template, form)
    else:
        blocked = reconcile(form, *map(read, args.reviews))
        require(not blocked, 'not cleared: ' + str(blocked))
        print('Both reviews accept all questions:', len(form), 'holdout digest:', sha(questions))
