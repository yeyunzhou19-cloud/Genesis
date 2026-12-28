"""Genesis Core 统一模型适配层（阶段1骨架）。

设计目标：
- 保留各候选官方 tokenizer / chat template / 协议 / 工具格式 / 采样默认。
- 可对接本地 OpenAI 兼容服务器，但当前不强制依赖。
- CPU 环境可做配置加载与请求构造自检；真实 generate 需 GPU/服务。

证据标签：本模块代码为已实现；模型前向为尚未验证。
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Optional, Protocol


ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = ROOT / "configs" / "candidates"


@dataclass
class SamplingParams:
    temperature: float = 0.7
    top_p: float = 0.95
    max_tokens: int = 2048
    stop: list[str] = field(default_factory=list)


@dataclass
class CandidateConfig:
    candidate_id: str
    model_id: str
    revision: str
    base_or_instruct: str
    license: str
    protocol: str  # chatml | harmony | nemotron | gemma | qwen
    tool_format: str
    trust_remote_code: bool = False
    tokenizer_source: str = "official"
    chat_template_source: str = "official"
    default_sampling: SamplingParams = field(default_factory=SamplingParams)
    openai_compatible_base_url: Optional[str] = None
    notes: str = ""
    evidence_label: str = "厂商公开数据"

    @classmethod
    def load(cls, candidate_id: str) -> "CandidateConfig":
        path = CONFIG_DIR / f"{candidate_id}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        samp = data.pop("default_sampling", {})
        return cls(**data, default_sampling=SamplingParams(**samp))


class ModelBackend(Protocol):
    def generate(self, messages: list[dict[str, Any]], tools: Optional[list[dict]] = None, **kwargs: Any) -> dict[str, Any]:
        ...


class OpenAICompatibleBackend:
    """可选后端：指向 vLLM/SGLang 等 OpenAI 兼容服务。当前默认不启用。"""

    def __init__(self, base_url: str, model: str, api_key: str = "EMPTY"):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key

    def generate(self, messages: list[dict[str, Any]], tools: Optional[list[dict]] = None, **kwargs: Any) -> dict[str, Any]:
        raise RuntimeError(
            "OpenAI 兼容后端未在本阶段连接真实服务。请在授权租卡并启动服务后设置 base_url。"
        )


class DryRunBackend:
    """CPU 自检：只回显规范化请求，不调用模型。"""

    def __init__(self, config: CandidateConfig):
        self.config = config

    def generate(self, messages: list[dict[str, Any]], tools: Optional[list[dict]] = None, **kwargs: Any) -> dict[str, Any]:
        return {
            "backend": "dry_run",
            "candidate_id": self.config.candidate_id,
            "model_id": self.config.model_id,
            "revision": self.config.revision,
            "protocol": self.config.protocol,
            "tool_format": self.config.tool_format,
            "messages": messages,
            "tools": tools or [],
            "sampling": asdict(self.config.default_sampling),
            "evidence_label": "模拟验证",
            "output_text": "",
            "note": "未调用真实模型权重",
        }


class GenesisModelAdapter:
    def __init__(self, candidate_id: str, backend: Optional[ModelBackend] = None):
        self.config = CandidateConfig.load(candidate_id)
        if backend is not None:
            self.backend = backend
        elif self.config.openai_compatible_base_url:
            self.backend = OpenAICompatibleBackend(
                self.config.openai_compatible_base_url, self.config.model_id
            )
        else:
            self.backend = DryRunBackend(self.config)

    def build_messages(self, user: str, system: Optional[str] = None) -> list[dict[str, Any]]:
        msgs: list[dict[str, Any]] = []
        if system:
            msgs.append({"role": "system", "content": system})
        msgs.append({"role": "user", "content": user})
        return msgs

    def generate(self, user: str, system: Optional[str] = None, tools: Optional[list[dict]] = None, **kwargs: Any) -> dict[str, Any]:
        messages = self.build_messages(user, system)
        return self.backend.generate(messages, tools=tools, **kwargs)


def list_candidates() -> list[str]:
    return sorted(p.stem for p in CONFIG_DIR.glob("*.json"))


if __name__ == "__main__":
    for cid in list_candidates():
        ad = GenesisModelAdapter(cid)
        out = ad.generate("ping", system="test")
        print(cid, out["model_id"], out["protocol"], out["evidence_label"])
