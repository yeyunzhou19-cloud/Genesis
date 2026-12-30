import json,subprocess,concurrent.futures
from pathlib import Path
def query(r):
    key=r['id']
    out=dict(id=key,status=r['status'],train_allowed=False)
    try:
        url='https://huggingface.co/api/datasets/'+key if '/' in key and not key.startswith('github:') else 'https://api.github.com/repos/'+key[7:]
        b=subprocess.check_output(['curl','-fsSL','--max-time','18',url],stderr=subprocess.DEVNULL)
        d=json.loads(b)
        if key.startswith('github:'):
            out.update(license=(d.get('license') or {}).get('spdx_id'),url=d['html_url'],branch=d['default_branch'])
        else:
            files=[x['rfilename'] for x in d['siblings']]
            out.update(license=(d.get('cardData') or {}).get('license'),url='https://huggingface.co/datasets/'+key,revision=d['sha'],gated=d.get('gated'),files=len(files),train_examples=[x for x in files if 'train' in x.lower()][:2])
        out['metadata']='ok'
    except Exception as e: out['metadata']='unverified'
    return out
if __name__=='__main__':
    root=Path(__file__).resolve().parent
    cards=json.loads((root.parent/'sources.json').read_text())+json.loads((root/'discovery.json').read_text())
    cards.extend(dict(id='github:'+repo,status='hold') for repo in ['exercism/problem-specifications','mledoze/countries','unicode-org/cldr-json','github/gitignore'])
    with concurrent.futures.ThreadPoolExecutor(6) as p: print(json.dumps(list(p.map(query,cards)),ensure_ascii=False,indent=2))
