#!/usr/bin/env python3
"""Experiment 0: engineering feasibility loop for one model on this machine.

Steps, each logged with status and error text:
 1 download (checked separately; here the local snapshot is hashed)
 2 load
 3 inference (greedy generation)
 4 training forward pass (loss)
 5 backward pass (gradients, LoRA or full)
 6 optimizer step + save training checkpoint (weights, optimizer, scheduler, RNG, step)
 7 resume training from the checkpoint and continue
 8 load the fine-tuned weights (merged) in a fresh model object
 9 independent inference with the fine-tuned weights

Usage:
  python exp0_engineering_check.py --model <dir> --model-id <id> --revision <sha> --out <dir> [--lora]
"""
import argparse, hashlib, json, os, platform, random, time, traceback
import torch


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def dir_hashes(d):
    out = {}
    for root, _, files in os.walk(d):
        for fn in files:
            p = os.path.join(root, fn)
            out[os.path.relpath(p, d)] = sha256(p)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--model-id", required=True)
    ap.add_argument("--revision", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--lora", action="store_true")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--threads", type=int, default=8)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    torch.set_num_threads(a.threads)
    log = {"experiment_id": "exp0-" + a.model_id.replace("/", "__") + ("-lora" if a.lora else "-full"),
           "model_id": a.model_id, "revision": a.revision, "seed": a.seed, "steps": {},
           "env": {"python": platform.python_version(), "torch": torch.__version__, "cuda_available": torch.cuda.is_available(),
                   "platform": platform.platform(), "cpu_count": os.cpu_count(), "threads": a.threads}}
    import transformers, peft
    log["env"]["transformers"] = transformers.__version__
    log["env"]["peft"] = peft.__version__
    from transformers import AutoModelForCausalLM, AutoTokenizer

    def step(name, fn):
        t = time.time()
        try:
            res = fn()
            log["steps"][name] = {"status": "ok", "seconds": round(time.time() - t, 2), "result": res}
            print(name, "ok", round(time.time() - t, 1), flush=True)
            return res
        except Exception as e:
            log["steps"][name] = {"status": "failed", "seconds": round(time.time() - t, 2),
                                  "error": f"{type(e).__name__}: {e}", "traceback": traceback.format_exc()}
            print(name, "FAILED", type(e).__name__, e, flush=True)
            return None

    state = {}

    def s1():
        hs = dir_hashes(a.model)
        w = {k: v for k, v in hs.items() if k.endswith(".safetensors")}
        return {"local_dir": a.model, "weight_sha256": w, "n_files": len(hs)}

    def s2():
        tok = AutoTokenizer.from_pretrained(a.model)
        if tok.pad_token is None:
            tok.pad_token = tok.eos_token
        model = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.float32)
        state["tok"], state["model"] = tok, model
        return {"parameters": sum(p.numel() for p in model.parameters()), "class": type(model).__name__,
                "dtype": str(next(model.parameters()).dtype)}

    prompt = "Question: What is 17 + 25?\nAnswer:"

    def gen(model, tok):
        enc = tok(prompt, return_tensors="pt")
        with torch.no_grad():
            g = model.generate(**enc, max_new_tokens=12, do_sample=False, pad_token_id=tok.pad_token_id)
        return tok.decode(g[0][enc["input_ids"].shape[1]:], skip_special_tokens=True)

    def s3():
        return {"prompt": prompt, "greedy_output": gen(state["model"], state["tok"])}

    texts = ["Question: What is 2 + 3?\nAnswer: 5", "Question: What is 10 + 7?\nAnswer: 17",
             "Question: What is 4 + 4?\nAnswer: 8", "Question: What is 9 + 1?\nAnswer: 10"]

    def batch():
        tok = state["tok"]
        enc = tok(texts, return_tensors="pt", padding=True)
        labels = enc["input_ids"].clone()
        labels[enc["attention_mask"] == 0] = -100
        return enc, labels

    def s4():
        torch.manual_seed(a.seed)
        model = state["model"]
        if a.lora:
            from peft import LoraConfig, get_peft_model
            cfg = LoraConfig(r=8, lora_alpha=16, lora_dropout=0.0, target_modules=["q_proj", "v_proj"], task_type="CAUSAL_LM")
            model = get_peft_model(model, cfg)
            state["model"] = model
        model.train()
        opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=1e-4)
        state["opt"] = opt
        enc, labels = batch()
        out = model(**enc, labels=labels)
        state["loss0"] = out.loss
        return {"loss": float(out.loss), "trainable_parameters": sum(p.numel() for p in model.parameters() if p.requires_grad),
                "mode": "lora" if a.lora else "full"}

    def s5():
        state["loss0"].backward()
        gs = [p.grad for p in state["model"].parameters() if p.requires_grad and p.grad is not None]
        return {"tensors_with_grad": len(gs), "grad_norm": float(torch.sqrt(sum((g.float() ** 2).sum() for g in gs)))}

    def train_steps(n, start):
        model, opt = state["model"], state["opt"]
        losses = []
        for i in range(n):
            enc, labels = batch()
            loss = model(**enc, labels=labels).loss
            loss.backward()
            opt.step()
            opt.zero_grad()
            losses.append(float(loss))
        return losses

    def s6():
        state["opt"].zero_grad()
        losses = train_steps(3, 0)
        ck = os.path.join(a.out, "checkpoint-step3")
        os.makedirs(ck, exist_ok=True)
        state["model"].save_pretrained(ck)
        torch.save({"optimizer": state["opt"].state_dict(), "step": 3, "torch_rng": torch.get_rng_state(),
                    "python_rng": random.getstate()}, os.path.join(ck, "trainer_state.pt"))
        state["losses_before"] = losses
        return {"losses": losses, "checkpoint": ck, "files": dir_hashes(ck)}

    def s7():
        ck = os.path.join(a.out, "checkpoint-step3")
        # rebuild model from the checkpoint, restore optimizer and RNG, continue 2 steps
        if a.lora:
            from peft import PeftModel
            base = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.float32)
            model = PeftModel.from_pretrained(base, ck, is_trainable=True)
        else:
            model = AutoModelForCausalLM.from_pretrained(ck, dtype=torch.float32)
        model.train()
        opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=1e-4)
        ts = torch.load(os.path.join(ck, "trainer_state.pt"), weights_only=False)
        opt.load_state_dict(ts["optimizer"])
        torch.set_rng_state(ts["torch_rng"])
        state["model"], state["opt"] = model, opt
        losses = train_steps(2, ts["step"])
        final = os.path.join(a.out, "checkpoint-step5")
        model.save_pretrained(final)
        state["final_ckpt"] = final
        return {"resumed_from_step": ts["step"], "losses_after_resume": losses, "checkpoint": final, "files": dir_hashes(final)}

    def s8():
        final = state["final_ckpt"]
        if a.lora:
            from peft import PeftModel
            base = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.float32)
            merged = PeftModel.from_pretrained(base, final).merge_and_unload()
            md = os.path.join(a.out, "merged-step5")
            merged.save_pretrained(md)
            state["tok"].save_pretrained(md)
            final = md
        m = AutoModelForCausalLM.from_pretrained(final, dtype=torch.float32).eval()
        state["ft"] = m
        state["ft_dir"] = final
        return {"loaded_from": final, "class": type(m).__name__, "files": dir_hashes(final)}

    def s9():
        return {"prompt": prompt, "greedy_output": gen(state["ft"], state["tok"])}

    for name, fn in [("1_download_and_hash", s1), ("2_load", s2), ("3_inference", s3), ("4_forward", s4),
                     ("5_backward", s5), ("6_save_checkpoint", s6), ("7_resume_training", s7),
                     ("8_load_finetuned", s8), ("9_independent_inference", s9)]:
        if step(name, fn) is None and name in ("1_download_and_hash", "2_load"):
            break
    log["peak_rss_mb"] = None
    try:
        import resource
        log["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
    except Exception:
        pass
    with open(os.path.join(a.out, "exp0_log.json"), "w") as f:
        json.dump(log, f, indent=1)
    print(json.dumps({k: v["status"] for k, v in log["steps"].items()}))


if __name__ == "__main__":
    main()
