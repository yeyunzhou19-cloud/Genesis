# Failures / incidents

## 2026-12-28
- GitHub REST API rate limit 403; used git ls-remote.
- Windows PowerShell rejected cmd-style `&`; use `;`.
- HF snapshot_download pulled ONNX; removed. Tokenizer files were missing until explicit hf_hub_download.
- First train attempt failed: transformers 5.27 `kernelize` → liger-kernels → `ModuleNotFoundError: triton` on Windows. Fix: `use_kernels=False` in `from_pretrained`.
- PowerShell `*>>` log may be UTF-16; prefer ASCII redirects later.
