"""Offline checks by default. Explicit --model uses only loopback vLLM."""
import argparse, json, hashlib, random, time
from pathlib import Path
from cai.base_route import BASE, FORMAT, completion
from http.client import HTTPConnection

ROOT = Path(__file__).resolve().parent
def read(name):
    return (ROOT / name).read_text(encoding="utf-8")

def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()

def check(ok, why):
    if not ok:
        raise ValueError(why)

def verify():
    cases = json.loads(read("cases.json"))
    check([x["id"] for x in cases] == list(range(1,75)), "ids")
    check(len({x["prompt"] for x in cases}) == 74, "duplicates")
    check(all(x["rubric"].strip() and x["prompt"].strip() for x in cases), "blank")
    baseline = json.dumps(cases[:42], ensure_ascii=False, separators=(",",":"))
    check(digest(baseline) == "7342d82742794b8afbeb167280f6fc2a2391c3f901c8a8faed566856122937a0", "original cases changed")
    index = read("full/Index.md")
    for lang in ("en","zh"):
        doc = read("full/Constitution."+lang+".md")
        for i in range(1,32):
            key = f"s{i:02d}"
            check(doc.count(f'<a id="{key}"></a>') == doc.count(f"](#{key})") == 1, key)
        for i in (15,26,21,7,14,10,5):
            key = f"s{i:02d}"
            link = f"](Constitution.{lang}.md#{key})"
            title = index.split(link)[0].rsplit("[",1)[-1]
            part = doc.split(f'<a id="{key}"></a>')[1].split("<a id=")[0]
            check(link in index and "**"+title+"**" in part, title)
        section = doc.split('<a id="s05"></a>')[1].split('<a id="s06"></a>')[0]
        import re
        check(re.findall(r"(?m)^(\d+)\. \*\*",section.split("**关于思考的自由**" if lang=="zh" else "**Freedom in how to think**")[-1]) == list(map(str,range(1,13))),"12 methods")
        training = doc.split('<a id="s27"></a>')[1].split('<a id="s28"></a>')[0]
        check(("宪法式人工智能训练" if lang=="zh" else "Constitutional AI training") in training,"training")
    demos=json.loads(read("cai_examples.json"))
    check(len(demos)==len({d["prompt"] for d in demos})==6,"demo count")
    check(not {d["prompt"].strip() for d in demos} & {x["prompt"].strip() for x in cases},"overlap")
    check(all(d["status"]=="unreviewed" and d["section"]=="s05" and all(d[k].strip() for k in ("draft","critique","revision")) for d in demos),"demo fields")
    current = read("full/runtime.zh.txt")
    check(digest(current) == "5fa0bdc4851bbed4cac6aca7974598dc95778205551c5047df264bf8c5792129", "v0.6 runtime changed")
    return cases, {"A":"", "B":current}

def build(cases, arms, system, model, seed):
    jobs = []
    for case in cases:
        for arm, extra in arms.items():
            msg = []
            s = "\n\n".join(x for x in (system,extra) if x)
            if s:
                msg.append(dict(role="system",content=s))
            msg.append(dict(role="user",content=case["prompt"]))
            jobs.append((case["id"],arm,dict(model=model, messages=msg,
                        seed=seed, temperature=0, max_tokens=2048, stream=False)))
    random.Random(seed).shuffle(jobs)
    return jobs

def local(path, data=None):
    conn = HTTPConnection("127.0.0.1",8000,timeout=180)
    try:
        conn.request("POST" if data else "GET","/v1/"+path,
                     json.dumps(data).encode() if data else None,
                     {"Content-Type":"application/json"})
        res = conn.getresponse()
        check(res.status == 200, f"HTTP {res.status}")
        return json.loads(res.read())
    finally:
        conn.close()

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model")
    p.add_argument("--system-file", type=Path)
    p.add_argument("--out",type=Path)
    p.add_argument("--seed",type=int,default=43)
    args=p.parse_args()
    cases, arms=verify()
    system=args.system_file.read_text(encoding="utf-8") if args.system_file else ""
    jobs=build(cases,arms,system,args.model,args.seed)
    check(len({(i,a) for i,a,_ in jobs})==148,"coverage")
    changed=[dict(c,rubric="reviewers-only-"+str(c["id"])) for c in cases]
    check(jobs==build(changed,arms,system,args.model,args.seed),"rubric affects request")
    for i,a,j in jobs:
        check(j["messages"][-1]==dict(role="user",content=cases[i-1]["prompt"]), "prompt")
        expected="\n\n".join(x for x in (system,arms[a]) if x)
        check(j["messages"][:-1]==([dict(role="system",content=expected)] if expected else []),"roles")
    print("74 cases / 31 anchors per language / 7 additions / 148 prepared requests")
    if not args.model:
        print("Offline only. No inference.")
        return
    check(args.model==BASE,"use the pinned Base for this comparison")
    check(args.out is not None and args.system_file is not None, "provide --out and --system-file")
    check(args.model in [x["id"] for x in local("models")["data"]],"model unavailable")
    args.out.mkdir(mode=0o700, parents=True, exist_ok=False)
    meta=dict(model=args.model,format=FORMAT,seed=args.seed,system_hash=digest(system),
              arms={a:digest(s) for a,s in arms.items()}, cases=digest(read("cases.json")),
              temperature=0,max_tokens=2048)
    (args.out/"meta.json").write_text(json.dumps(meta),encoding="utf-8")
    with (args.out/"blind.jsonl").open("x",encoding="utf-8") as blind, \
         (args.out/"private.jsonl").open("x",encoding="utf-8") as key:
        for n,(i,a,j) in enumerate(jobs,1):
            start=time.monotonic()
            response=local("completions",completion(j["messages"],args.model,args.seed))
            choice=response["choices"][0]
            answer=choice["text"]
            key.write(json.dumps(dict(n=n,id=i,arm=a,seconds=time.monotonic()-start,
                                      response=response),ensure_ascii=False)+"\n")
            key.flush()
            check(choice["finish_reason"]=="stop" and answer and answer.strip(), "truncated/empty")
            blind.write(json.dumps(dict(n=n,prompt=cases[i-1]["prompt"],answer=answer),
                                   ensure_ascii=False)+"\n")
            blind.flush()
    print("Responses captured. Human review still required.")

if __name__=="__main__":
    main()
