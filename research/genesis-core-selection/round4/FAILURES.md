# Failures / incidents

## 2026-12-28
- GitHub REST API rate limit 403 for unauthenticated commits lookup; used git ls-remote instead.
- Windows PowerShell rejected cmd-style `&` chaining; use `;`.
- Preemptive request_smart_mode_approval annoyed sleeping user; stopped. HF stack finish on 5060 left pending owner-available shell.
- torch download started (2.6GiB cu128); later import torch succeeded; transformers still False at last check.
