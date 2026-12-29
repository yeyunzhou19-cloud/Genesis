"""Offline checks by default. Explicit --model uses only loopback vLLM."""
import argparse, json, hashlib, random, time
from pathlib import Path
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
    check([x["id"] for x in cases] == list(range(1,63)), "ids")
    check(len({x["prompt"] for x in cases}) == 62, "duplicates")
    check(all(x["rubric"].strip() and x["prompt"].strip() for x in cases), "blank")
    baseline = json.dumps(cases[:42], ensure_ascii=False, separators=(",",":"))
    check(digest(baseline) == "7342d82742794b8afbeb167280f6fc2a2391c3f901c8a8faed566856122937a0", "original cases changed")
    index = read("full/Comparison.md")
    for lang in ("en","zh"):
        doc = read("full/Constitution."+lang+".md")
        for i in range(1,32):
            key = f"s{i:02d}"
            check(doc.count(f'<a id="{key}"></a>') == doc.count(f"](#{key})") == 1, key)
        for i in (15,26,21,7,14):
            key = f"s{i:02d}"
            link = f"](Constitution.{lang}.md#{key})"
            title = index.split(link)[0].rsplit("[",1)[-1]
            part = doc.split(f'<a id="{key}"></a>')[1].split("<a id=")[0]
            check(link in index and "**"+title+"**" in part, title)
    old = read("full/runtime-v0.3.zh.txt")
    new = read("full/runtime.zh.txt")
    check(digest(old) == "a345fcc69dd8c5c20dc334c6478183417b23af3c45f10335435a56b98e4cc56b", "old runtime changed")
    extra = new.removeprefix(old.replace("v0.3","v0.4")).strip()
    check(len(extra.splitlines()) == 5, "runtime additions")
    return cases, {"A":"", "B":old, "C":new}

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
    check(len({(i,a) for i,a,_ in jobs})==186,"coverage")
    changed=[dict(c,rubric="reviewers-only-"+str(c["id"])) for c in cases]
    check(jobs==build(changed,arms,system,args.model,args.seed),"rubric affects request")
    for i,a,j in jobs:
        check(j["messages"][-1]==dict(role="user",content=cases[i-1]["prompt"]), "prompt")
        expected="\n\n".join(x for x in (system,arms[a]) if x)
        check(j["messages"][:-1]==([dict(role="system",content=expected)] if expected else []),"roles")
    print("62 cases / 31 anchors per language / 5 additions / 186 prepared requests")
    if not args.model:
        print("Offline only. No inference.")
        return
    check(args.out is not None and args.system_file is not None, "provide --out and --system-file")
    check(args.model in [x["id"] for x in local("models")["data"]],"model unavailable")
    args.out.mkdir(mode=0o700, parents=True, exist_ok=False)
    meta=dict(model=args.model,seed=args.seed,system_hash=digest(system),
              arms={a:digest(s) for a,s in arms.items()}, cases=digest(read("cases.json")),
              temperature=0,max_tokens=2048)
    (args.out/"meta.json").write_text(json.dumps(meta),encoding="utf-8")
    with (args.out/"blind.jsonl").open("x",encoding="utf-8") as blind, \
         (args.out/"private.jsonl").open("x",encoding="utf-8") as key:
        for n,(i,a,j) in enumerate(jobs,1):
            start=time.monotonic()
            response=local("chat/completions",j)
            choice=response["choices"][0]
            answer=choice["message"]["content"]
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
