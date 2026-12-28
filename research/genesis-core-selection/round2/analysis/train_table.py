import json, glob, os
for p in sorted(glob.glob("/workspace/core-sel-work/round2/runs/*/train_log.json")):
    l=json.load(open(p))
    print(os.path.basename(os.path.dirname(p)), "rows",l["rows"],"steps",l["global_step"],"ep",l["epochs_completed_equiv"],
      "nonpad",l["nonpad_tokens_seen_est"],"comp",l["completion_tokens_seen_est"],"padded",l["padded_tokens_processed_est"],
      "flops",l["train_flops_est_6N_padded_tokens"],"sec",l["train_seconds"],"loss",round(l["train_loss"],4),"sha",l["data_sha256"][:10], "mode", l["budget_mode"], l["token_budget"])
