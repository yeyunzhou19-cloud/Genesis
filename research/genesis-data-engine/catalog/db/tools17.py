"""Inert text validation. No tool invocation, schema execution or external lookups."""
import re,json,hashlib,sys,os,csv
from collections import Counter
from pathlib import Path
from warehouse import digest,norm,dump
from screen13 import BAD

def parse(row):
    if 'conversations' in row:
        turns=row['conversations']
        q=next(x['value'] for x in turns if x['from']=='human')
        replies=[x['value'] for x in turns if x['from']=='gpt']
        blocks=[b for t in replies for b in re.findall('<tool_call>(.*?)</tool_call>',t,re.S)]
        if len(blocks)!=sum(t.count('<tool_call>') for t in replies):raise ValueError()
        if not blocks:return q,[],[]
        description=re.search(r'<tools>\s*(\[.*?\])\s*</tools>',turns[0]['value'],re.S)[1]
        tools=[x['function'] for x in json.loads(description)]
        calls=[json.loads(b) for b in blocks]
        if sum(x['value'].count('<tool_response>') for x in turns if x['from']=='tool')!=len(calls):
            raise ValueError('result count')
    else:
        chat=row['chat']
        q=chat.split('USER:',1)[1].split('ASSISTANT:',1)[0].strip()
        blocks=re.findall(r'<functioncall>\s*(.*?)\s*<\|endoftext\|>',chat,re.S)
        if len(blocks)!=chat.count('<functioncall>'):raise ValueError()
        if not blocks:return q,[],[]
        if chat.count('FUNCTION RESPONSE:')!=len(blocks):raise ValueError('result count')
        tools=[]
        text=row['system']
        decoder=json.JSONDecoder()
        while '{' in text:
            text=text[text.index('{'):]
            tool,end=decoder.raw_decode(text)
            tools.append(tool)
            text=text[end:]
        calls=[]
        for b in blocks:
            b=re.sub(r'("arguments"\s*:\s*)\'({.*})\'(\s*})$',r'\1\2\3',b,flags=re.S)
            calls.append(json.loads(b))
    return q,tools,calls

def validate(tools,calls):
    defs={t['name']:t['parameters'] for t in tools}
    if len(defs)!=len(tools):return 'duplicate_declaration'
    types={'integer':(int,),'number':(float,int),'boolean':(bool,),'string':(str,),'object':(dict,),'array':(list,)}
    for call in calls:
        if call['name'] not in defs:return 'unknown_function'
        schema=defs[call['name']]
        props=schema.get('properties',{})
        args=call['arguments']
        if isinstance(args,str):args=json.loads(args)
        if not isinstance(args,dict):return 'not_object'
        if set(schema.get('required',[]))-set(args):return 'missing'
        if set(args)-set(props):return 'extra'
        for k,v in args.items():
            spec=props[k]
            if spec.get('type') not in types:return 'unsupported'
            if type(v) not in types[spec['type']]:return 'type'
            if 'enum' in spec and v not in spec['enum']:return 'enum'
    return 'shape_ok'

def run(raw,manifest,out):
    seen=set()
    report={}
    with out.open('x') as fp:
        w=csv.writer(fp)
        w.writerow(['file','row','calls','signature_hash'])
        for src in manifest:
            p=raw/src['name']
            with p.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=src['sha256']:raise ValueError('digest')
            stats=Counter()
            names=set()
            signatures=set()
            for i,r in enumerate(json.loads(p.read_bytes())):
                try:
                    q,tools,calls=parse(r)
                    if not calls:stats['no_call']+=1;continue
                    state=validate(tools,calls)
                    if state!='shape_ok':stats[state]+=1;continue
                    if not norm(q) or BAD.search(dump(r)):stats['contact_control_or_empty']+=1;continue
                    identity=digest(norm(q))
                    if identity in seen:stats['repeat_prompt']+=1;continue
                    seq=tuple(c['name'] for c in calls)
                    if not all(isinstance(k,str) and k for k in seq):raise ValueError()
                    signature=digest(dump(seq))
                except (ValueError,KeyError,IndexError,TypeError,StopIteration,AttributeError):
                    stats['parse_or_pairing']+=1;continue
                seen.add(identity)
                signatures.add(signature)
                names.update(seq)
                stats['single' if len(calls)==1 else 'multi']+=1
                w.writerow([src['name'],i,len(calls),signature])
            report[src['name']]=dict(rows=sum(stats.values()),checks=stats,names=len(names),ordered_name_sequences=len(signatures))
    return report

if __name__=='__main__':
    os.umask(0o077)
    print(json.dumps(run(Path(sys.argv[1]),json.loads(Path(__file__).with_name('manifest17.json').read_text()),Path(sys.argv[2])),indent=2))
