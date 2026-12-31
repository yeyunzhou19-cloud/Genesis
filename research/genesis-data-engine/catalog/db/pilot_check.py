"""Read-only validation and exact evaluation. No training or execution of predicted calls."""
from pathlib import Path
import argparse,collections,json,sqlite3,contextlib
from pilot_tasks import generate,check,encode

def read(p):
    return [json.loads(line) for line in p.read_text(encoding='utf-8').splitlines()]
def unique(pairs):
    result={}
    for k,v in pairs:
        check(k not in result,'duplicate key')
        result[k]=v
    return result
def correct(area,expected,pred):
    if not isinstance(pred,str):return False
    if area=='table':return pred.strip()==expected
    try:return encode(json.loads(pred,object_pairs_hook=unique))==encode(json.loads(expected))
    except (ValueError,RecursionError):return False
def verify(folder):
    all_rows=sorted(generate(),key=lambda x:x['id'])
    train=[r for r in all_rows if r['split']=='candidate']
    ev=[r for r in all_rows if r['split']=='eval']
    check(len({r['id'] for r in all_rows})==192 and (len(train),len(ev))==(128,64),'coverage')
    check(not {r['family'] for r in ev}&{r['family'] for r in train},'family leakage')
    check(read(folder/'candidates.jsonl')==train,'candidate changed')
    check(read(folder/'eval_inputs.jsonl')==[dict(id=x['id'],prompt=x['messages'][0]['content']) for x in ev],'evaluation inputs')
    check(read(folder/'eval_key.jsonl')==[dict(id=x['id'],answer=x['messages'][1]['content'],area=x['area']) for x in ev],'answer key')
    with contextlib.closing(sqlite3.connect((folder/'tables23.sqlite').resolve().as_uri()+'?mode=ro',uri=True)) as c:
        c.execute('pragma trusted_schema=off')
        check(c.execute('pragma integrity_check').fetchall()==[('ok',)],'sqlite')
        check(c.execute('select count(*),sum(sample),sum(train_allowed) from tables23').fetchone()==(11321,50,0),'quarantine')
    return {'candidate':len(train),'eval':len(ev),'released':0}
def score(key,answers):
    predictions=unique((r['id'],r['prediction']) for r in answers)
    check(len(predictions)==len(key) and set(predictions)=={r['id'] for r in key},'require one prediction per ID')
    totals=collections.Counter()
    hits=collections.Counter()
    for r in key:
        area=r['area']
        totals[area]+=1
        hits[area]+=int(correct(area,r['answer'],predictions[r['id']]))
    return {k:{'correct':hits[k],'total':totals[k]} for k in totals}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--predictions',type=Path)
    a=p.parse_args()
    info=verify(a.folder)
    if a.predictions:info['score']=score(read(a.folder/'eval_key.jsonl'),read(a.predictions))
    print(json.dumps(info,indent=2))
