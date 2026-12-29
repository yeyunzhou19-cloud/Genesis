"""Pinned Genesis post-training identity; no IT fallback or native chat template."""
import hashlib
import json
from pathlib import Path

MODEL='google/gemma-4-31B'
REV='5bbc2fb1c1b2c611d06e3d9f23c170ba21659d89'
BASE=MODEL+'@'+REV
MANIFEST='gemma-4-31b/tools/hf_weight_manifest_base_5bbc2fb1.json'
SHARDS={'model-00001-of-00002.safetensors':'186fa361e76abbb5f48ffb3d9965181a5da33522e39c25eb75d7241da1637aac',
        'model-00002-of-00002.safetensors':'b78ae8294981a6d674c47f2261d34240b7539bbeafb4f7d0525f6167946e6da0'}
FORMAT='genesis-text-v1'
ALIASES={'A':BASE,'B':BASE,**{a:'genesis-base-'+REV[:8]+'-'+a for a in 'CDE'}}

def require(ok,msg):
    if not ok:
        raise ValueError(msg)

def verify_manifest(manifest):
    require((manifest['model_id'],manifest['revision'])==(MODEL,REV),'Base model and revision required')
    files=manifest['files']
    require({f['path']:f['lfs_sha256'] for f in files if f['path'].endswith('.safetensors')}==SHARDS,
            'expected pinned Base shards')
    names=set(SHARDS)|{'model.safetensors.index.json','config.json','tokenizer.json',
                       'tokenizer_config.json','generation_config.json','processor_config.json'}
    require(len(files)==len(names) and {f['path'] for f in files}==names,'Base file list mismatch')
    return files

def weights(path,core):
    files=verify_manifest(json.loads((core/MANIFEST).read_text(encoding='utf8')))
    require(not (path/'adapter_config.json').exists() and not (path/'chat_template.jinja').exists(),
            'use a clean Base snapshot, not IT or an adapter')
    require({x.name for x in path.glob('*.safetensors')}==set(SHARDS),'Base shards missing or mixed')
    for f in files:
        file=path/f['path']
        require(file.stat().st_size==f['size'],'file size mismatch '+f['path'])
        if f['path'] not in SHARDS:
            raw=file.read_bytes()
            actual=(hashlib.sha256(raw).hexdigest() if f['lfs_sha256'] else
                    hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest())
            require(actual==(f['lfs_sha256'] or f['git_oid']),'metadata mismatch '+f['path'])
    for name,expected in SHARDS.items():
        with (path/name).open('rb') as fd:
            require(hashlib.file_digest(fd,'sha256').hexdigest()==expected,'not Base: '+name)

def render(messages):
    """Use plain text role labels. Indent continuation lines, including quoted role labels."""
    parts=[]
    for i,m in enumerate(messages):
        role=m['role']
        require(role in ('user','assistant') or (role=='system' and i==0),'invalid role')
        parts.append(role+':\n  '+m['content'].replace('\n','\n  ')+'\n')
    require(messages and messages[-1]['role']=='user','missing final query')
    return ''.join(parts)+'assistant:\n  '

def completion(messages,model,seed=43):
    require(model in ALIASES.values(),'not a Genesis Base endpoint')
    return dict(model=model,prompt=render(messages),temperature=0,seed=seed,max_tokens=2048,
                add_special_tokens=True,stop=['\nuser:', '\nsystem:', '\nassistant:'],stream=False)

def verify_arm(meta,arm):
    require(arm in 'CDE' and meta.get('arm')==arm and meta.get('model')==MODEL
            and meta.get('revision')==REV and meta.get('format')==FORMAT,'wrong adapter origin')

if __name__=='__main__':
    import sys,os
    root=Path(__file__).resolve().parents[1]
    weights(Path(sys.argv[1]),Path(os.environ.get('GENESIS_CORE',root.parent/'genesis-core-selection/core-selection')))
    print('Verified',BASE)
