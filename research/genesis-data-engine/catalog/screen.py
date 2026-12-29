"""Standalone pre-screen. Prints counts only. Never exports training data."""
from collections import Counter
from pathlib import Path
import json
import math
import re
import sys

HOME = Path(__file__).resolve().parent
FIELDS = set('id url status domain stage license scale origin observation check checked'.split())


def catalog(rows):
    entries = {}
    for r in rows:
        if not all(isinstance(r.get(k),str) and r[k].strip() for k in FIELDS):
            raise ValueError('missing field')
        key = r['id']
        if key.casefold() in entries or r['url']!='https://huggingface.co/datasets/'+key:
            raise ValueError('duplicate or mismatched URL')
        if r.get('train_allowed') is not False or r['status'] not in {'review','hold','exclude','eval'}:
            raise ValueError('no training permissions in this inventory')
        if r['revision'] is not None and not re.fullmatch('[0-9a-f]{40}',r['revision']):
            raise ValueError('invalid revision')
        if '-NC-' in r['license'].upper() and r['status']!='exclude':
            raise ValueError('NC must be excluded')
        if (r['status']=='eval') != (r['stage']=='评测隔离'):
            raise ValueError('evaluation isolation')
        entries[key.casefold()] = r
    return entries


def inspect(source,row):
    if source['status'] in ('eval','exclude'):
        return source['status']
    if not isinstance(row,dict):
        return 'invalid'
    key = source['id']
    if key=='HuggingFaceH4/ultrafeedback_binarized':
        a,b = row.get('score_chosen'),row.get('score_rejected')
        if not all(type(x) in (int,float) and 1<=x<=10 and math.isfinite(x) for x in (a,b)):
            return 'invalid_score'
        if a<=b:
            return 'tie' if a==b else 'reversed'
    if key=='m-a-p/COIG-CQIA':
        rights = row.get('copyright')
        if not isinstance(rights,str) or not rights.strip() or '暂无' in rights:
            return 'unknown_rights'
    if key=='OpenAssistant/oasst1':
        if row.get('deleted') is not False or row.get('review_result') is not True:
            return 'unreviewed_or_deleted'
        if not all(row.get(k) for k in ('message_id','message_tree_id','role','text')):
            return 'incomplete_message'
    if key=='nvidia/OpenCodeInstruct':
        if type(row.get('average_test_score')) not in (float,int) or row['average_test_score']!=1:
            return 'reported_tests_incomplete'
    if key=='AI-MO/NuminaMath-TIR':
        if not all(isinstance(row.get(k),str) and row[k].strip() for k in ('problem','solution')):
            return 'incomplete_math'
    return 'pending_review' if source['status']=='review' else 'hold'


if __name__=='__main__':
    entries = catalog(json.loads((HOME/'sources.json').read_text(encoding='utf8')))
    if len(sys.argv)==1:
        report = Counter(r['status'] for r in entries.values())
    elif len(sys.argv)==3:
        source = entries[sys.argv[1].casefold()]
        with open(sys.argv[2],encoding='utf8') as f:
            report = Counter(inspect(source,json.loads(line)) for line in f if line.strip())
    else:
        raise SystemExit('python screen.py [DATASET_ID local.jsonl]')
    print(json.dumps(dict(counts=report,approved=0),sort_keys=True))
