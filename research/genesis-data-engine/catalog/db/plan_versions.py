"""Small immutable mix revisions, based on the same locked Genesis grading snapshot."""
import argparse,contextlib,json,os,tempfile
from pathlib import Path
from release_plan import WEIGHTS,canonical,digest,filehash,plan,preflight,require,ro

def verify_revision(value):
    body=value['body']
    require(value['id']==digest(body) and body['schema']==1,'changed revision')
    require(body['training_ready'] is False and body['mix']['approved']==0,'not an approval format')
    return body

def compare(first,second):
    a,b=map(verify_revision,(first,second))
    require(a['base']==b['base'] and a['snapshot_sha']==b['snapshot_sha'],'different inventory')
    changes={}
    for domain,r in b['mix']['allocation'].items():
        prior=a['mix']['allocation'][domain]
        changes[domain]={k:r[k]-prior[k] for k in ('target','sft_inventory_gap','approval_gap')}
    return dict(previous=first['id'],current=second['id'],changes=changes)

def save(folder,body):
    revision={'id':digest(body),'body':body}
    verify_revision(revision)
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    path=folder/(revision['id']+'.json')
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        temp=Path(tmp)/'proposal'
        with temp.open('x',encoding='utf-8') as f:
            json.dump(revision,f,indent=2,ensure_ascii=False,sort_keys=True)
            f.write('\n')
            f.flush()
            os.fsync(f.fileno())
        temp.chmod(0o600)
        try:os.link(temp,path)
        except FileExistsError:
            require(not path.is_symlink() and path.read_bytes()==temp.read_bytes(),'existing revision changed')
    return revision

def freeze(db,receipt,folder,weights,target,parent=None):
    checked=preflight(db,receipt)
    base=checked['version']
    snapshot=filehash(db)
    if parent is not None:
        earlier=verify_revision(parent)
        require(earlier['base']==base and earlier['snapshot_sha']==snapshot,'parent mismatch')
    with contextlib.closing(ro(db)) as c:
        mix=plan(c,weights,target)
    covered=sum(min(x['sft_review'],x['target']) for x in mix['allocation'].values())
    return save(folder,dict(schema=1,base=base,snapshot_sha=snapshot,parent=None if parent is None else parent['id'],
        mix=mix,inventory_ceiling=covered,sft_shortfall=target-covered,training_ready=False))

def queue(db):
    with contextlib.closing(ro(db)) as c:
        result=[]
        for alias,pos,reason in c.execute("select alias,pos,reason from inventory where grade=1 order by alias,pos"):
            result.append(dict(alias=alias,pos=pos,reason=reason,train_allowed=False))
        return result

if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser()
    cmd=p.add_subparsers(required=True,dest='cmd')
    a=cmd.add_parser('freeze')
    for key in ['db','receipt','folder']:a.add_argument(key,type=Path)
    a.add_argument('--weights',type=Path)
    a.add_argument('--target',type=int,default=1000000)
    a.add_argument('--parent',type=Path)
    a=cmd.add_parser('diff')
    a.add_argument('first',type=Path);a.add_argument('second',type=Path)
    cmd.add_parser('queue').add_argument('db',type=Path)
    args=p.parse_args()
    def read(path):return json.loads(path.read_bytes())
    if args.cmd=='freeze':
        result=freeze(args.db,args.receipt,args.folder,read(args.weights) if args.weights else WEIGHTS,
                   args.target,read(args.parent) if args.parent else None)
    elif args.cmd=='diff':result=compare(read(args.first),read(args.second))
    else:result=queue(args.db)
    print(json.dumps(result,indent=2,ensure_ascii=False))
