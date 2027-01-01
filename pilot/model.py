"""One-GPU BF16 LoRA pilot. Keep all private paths outside git."""
import json, os, sys, time, math
from pathlib import Path

def read(path):
    rows = []
    for i, line in enumerate(Path(path).read_text().splitlines(), 1):
        r = json.loads(line)
        m = r.get("messages") or [{"role":"user","content":r.get("prompt")},
                                  {"role":"assistant","content":r.get("answer")}]
        roles = [a["role"] for a in m]
        if roles[:1] == ["system"]:
            roles = roles[1:]
        if not roles or roles != ["user","assistant"]*(len(roles)//2) or any(
            not isinstance(a.get("content"), str) or not a["content"].strip() for a in m):
            raise ValueError(f"{path}:{i} invalid conversation")
        rows.append(m)
    if not rows:
        raise ValueError("empty data")
    return rows

def check(train, test):
    seen = set()
    for row in train + test:
        key = tuple(" ".join(a["content"].casefold().split()) for a in row if a["role"]=="user")
        if key in seen:
            raise ValueError("duplicate user turns within/across splits")
        seen.add(key)

def encode(tok, row):
    prefix = tok.apply_chat_template(row[:-1], tokenize=False, add_generation_prompt=True,
                                     enable_thinking=False)
    p = tok.encode(prefix, add_special_tokens=False)
    a = tok.encode(row[-1]["content"], add_special_tokens=False)
    if not p or not a or len(p)+len(a)+1 > 2048:
        raise ValueError("empty or over 2048 tokens")
    if a[-1] != tok.eos_token_id:
        a.append(tok.eos_token_id)
    return p+a, [-100]*len(p)+a

def run(mode, trainpath, testpath, root):
    train, test = read(trainpath), read(testpath)
    check(train, test)
    print("train",len(train),"holdout",len(test))
    if mode=="check":
        return
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from peft import LoraConfig, get_peft_model, PeftModel
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise RuntimeError("BF16 GPU required")
    base = os.environ["BASE"]
    out = Path(root)
    torch.manual_seed(42)
    tok = AutoTokenizer.from_pretrained(base, local_files_only=True)
    data = [encode(tok,r) for r in (train if mode=="train" else test)]
    net = AutoModelForCausalLM.from_pretrained(base, dtype=torch.bfloat16,
        device_map={"":0}, local_files_only=True)
    net.config.use_cache = False

    def loss(pair):
        x,y = [torch.tensor([v],device="cuda") for v in pair]
        value = net(input_ids=x, attention_mask=torch.ones_like(x), labels=y).loss
        if not torch.isfinite(value):
            raise RuntimeError("nonfinite loss")
        return value

    if mode=="train":
        out.mkdir(parents=True,exist_ok=False)
        targets = [n for n,m in net.named_modules() if isinstance(m, torch.nn.Linear)
                   and n.split(".")[-1] in ("q_proj","v_proj")]
        if not targets:
            raise RuntimeError("check attention projection names")
        net = get_peft_model(net, LoraConfig(task_type="CAUSAL_LM",r=8,lora_alpha=16,
                                            target_modules=targets))
        net.print_trainable_parameters()
        net.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant":False})
        net.train()
        params = [p for p in net.parameters() if p.requires_grad]
        opt = torch.optim.AdamW(params, lr=5e-5)
        steps = int(os.getenv("STEPS","10"))
        if steps < 1 or steps > len(data):
            raise ValueError("STEPS must fit one epoch")
        start = time.monotonic()
        for i,j in enumerate(torch.randperm(len(data))[:steps].tolist(),1):
            opt.zero_grad(set_to_none=True)
            l = loss(data[j])
            l.backward()
            norm = torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True)
            if not norm.item():
                raise RuntimeError("no gradient")
            opt.step()
            print(i,l.item(),time.monotonic()-start,torch.cuda.max_memory_allocated(),flush=True)
            if i%100==0:
                net.save_pretrained(out/f"step-{i}")
        net.save_pretrained(out/"adapter")
    elif mode=="evaluate":
        net = PeftModel.from_pretrained(net, str(out/"adapter")).eval()
        def score():
            return math.fsum(loss(pair).item() for pair in data)/len(data)
        with torch.no_grad():
            with net.disable_adapter():
                before = score()
            after = score()
        print(json.dumps(dict(base_mean_loss=before,adapter_mean_loss=after)))
    elif mode=="merge":
        folder = out/"merged"
        folder.mkdir(exist_ok=False)
        net = PeftModel.from_pretrained(net,str(out/"adapter")).merge_and_unload(safe_merge=True)
        net.config.use_cache = True
        net.save_pretrained(folder)
        tok.save_pretrained(folder)
    else:
        raise ValueError(mode)

if __name__=="__main__":
    run(*sys.argv[1:])
