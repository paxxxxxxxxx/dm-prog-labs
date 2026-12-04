#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多供应商 LLM 网关（llm_gateway.py）

设计要点（对应实验指南 2.1 / 2.2）：
    * 系统里所有大模型调用只走 chat() 一个入口，业务代码不知道供应商是谁；
    * 供应商差异由 .env 的 LLM_PROVIDER + 下面的预设表决定；
    * 任何失败（未配置 / 网络 / 429 / 超时 / 返回体异常）都 return None，由调用方降级；
    * 失败原因记在 last_error 里，供 /api/llm/status 和前端观测面板读取。
"""

from __future__ import annotations

import json
import os
import time
from typing import Iterable

import httpx

# ---------------------------------------------------------------------------
# 供应商预设表：新增一家供应商 = 在这里加一行，业务代码不用动
# ---------------------------------------------------------------------------
PROVIDERS: dict[str, dict] = {
    "openai": {
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
    },
    "deepseek": {
        "label": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
    },
    "moonshot": {
        "label": "Moonshot",
        "base_url": "https://api.moonshot.cn/v1",
        "model": "moonshot-v1-8k",
    },
    "dashscope": {
        "label": "阿里百炼",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
    },
    "custom": {
        "label": "本地 / 自建（OpenAI 兼容）",
        "base_url": "http://127.0.0.1:8080/v1",
        "model": "local-model",
    },
}

DEFAULT_TIMEOUT = 30.0


def _load_dotenv(path: str = ".env") -> None:
    """极简 .env 读取：KEY=VALUE，# 开头为注释；不覆盖已存在的环境变量。"""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


class LLMGateway:
    """所有大模型调用的唯一入口。"""

    def __init__(self, env_file: str | None = None):
        _load_dotenv(env_file or os.environ.get("LLM_ENV_FILE", ".env"))
        self.provider: str = os.environ.get("LLM_PROVIDER", "").strip().lower()
        self.api_key: str = os.environ.get("LLM_API_KEY", "").strip()
        preset = PROVIDERS.get(self.provider, {})
        # .env 里显式写的 base_url / model 优先，没写就取预设表
        self.base_url: str = (os.environ.get("LLM_BASE_URL") or preset.get("base_url", "")).rstrip("/")
        self.model: str = os.environ.get("LLM_MODEL") or preset.get("model", "")
        self.timeout: float = float(os.environ.get("LLM_TIMEOUT", DEFAULT_TIMEOUT))
        self.last_error: str | None = None
        self.last_latency_ms: float | None = None
        self.call_count = 0
        self.fail_count = 0

    # -- 状态 ---------------------------------------------------------------
    @property
    def enabled(self) -> bool:
        """是否具备真实调用条件：有供应商、有地址、有 Key（本地服务允许 key=local）。"""
        if not self.provider or not self.base_url or not self.model:
            return False
        if self.provider == "custom":
            return bool(self.api_key)
        return bool(self.api_key)

    def status(self) -> dict:
        return {
            "provider": self.provider or None,
            "provider_label": PROVIDERS.get(self.provider, {}).get("label"),
            "model": self.model or None,
            "enabled": self.enabled,
            "base_url": self.base_url or None,
            "last_error": self.last_error,
            "call_count": self.call_count,
            "fail_count": self.fail_count,
            "latency_ms": self.last_latency_ms,
        }

    def set_provider(self, provider: str) -> dict:
        """加分题 D：运行期切换供应商，不用重启进程。"""
        provider = (provider or "").lower()
        if provider not in PROVIDERS:
            return {"ok": False, "error": f"未知供应商：{provider}"}
        self.provider = provider
        preset = PROVIDERS[provider]
        # 已显式配过的 base_url/model 在切换时以预设为准（否则切了也没变化）
        self.base_url = (os.environ.get(f"LLM_BASE_URL_{provider.upper()}") or preset["base_url"]).rstrip("/")
        self.model = os.environ.get(f"LLM_MODEL_{provider.upper()}") or preset["model"]
        self.api_key = (os.environ.get(f"LLM_API_KEY_{provider.upper()}")
                        or os.environ.get("LLM_API_KEY", "")).strip()
        self.last_error = None
        return {"ok": True, **self.status()}

    # -- 调用 ---------------------------------------------------------------
    def chat(self, messages: Iterable[dict], temperature: float = 0.7,
             max_tokens: int = 600, timeout: float | None = None) -> str | None:
        """OpenAI 兼容调用；成功返回文本，失败返回 None（并写 last_error）。"""
        self.call_count += 1
        if not self.enabled:
            self.last_error = "未配置 LLM_API_KEY 或供应商不可用"
            self.fail_count += 1
            return None

        payload = {
            "model": self.model,
            "messages": list(messages),
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        t0 = time.perf_counter()
        try:
            with httpx.Client(timeout=timeout or self.timeout) as client:
                r = client.post(f"{self.base_url}/chat/completions", json=payload,
                                headers={"Authorization": f"Bearer {self.api_key}",
                                         "Content-Type": "application/json"})
            self.last_latency_ms = round((time.perf_counter() - t0) * 1000, 1)
            if r.status_code == 429:
                self.last_error = "供应商限流（429），请稍后再试"
                self.fail_count += 1
                return None
            if r.status_code >= 400:
                self.last_error = f"HTTP {r.status_code}: {r.text[:160]}"
                self.fail_count += 1
                return None
            data = r.json()
            text = (data.get("choices") or [{}])[0].get("message", {}).get("content", "")
            if not text or not str(text).strip():
                self.last_error = "模型返回空内容"
                self.fail_count += 1
                return None
            self.last_error = None
            return str(text).strip()
        except httpx.TimeoutException:
            self.last_latency_ms = round((time.perf_counter() - t0) * 1000, 1)
            self.last_error = f"调用超时（>{timeout or self.timeout:.0f}s）"
            self.fail_count += 1
            return None
        except Exception as e:                      # 网络、解析、证书……
            self.last_latency_ms = round((time.perf_counter() - t0) * 1000, 1)
            self.last_error = f"{type(e).__name__}: {str(e)[:120]}"
            self.fail_count += 1
            return None

    def chat_stream(self, messages: Iterable[dict], temperature: float = 0.7,
                    max_tokens: int = 600) -> Iterable[str]:
        """加分题 A：流式输出。逐块 yield 文本；失败时 yield 一个错误事件后结束。"""
        self.call_count += 1
        if not self.enabled:
            self.last_error = "未配置 LLM_API_KEY 或供应商不可用"
            self.fail_count += 1
            yield json.dumps({"type": "error", "message": self.last_error}, ensure_ascii=False)
            return

        payload = {"model": self.model, "messages": list(messages), "temperature": temperature,
                   "max_tokens": max_tokens, "stream": True}
        t0 = time.perf_counter()
        try:
            with httpx.Client(timeout=self.timeout) as client:
                with client.stream("POST", f"{self.base_url}/chat/completions", json=payload,
                                   headers={"Authorization": f"Bearer {self.api_key}"}) as resp:
                    if resp.status_code >= 400:
                        self.last_error = f"HTTP {resp.status_code}"
                        self.fail_count += 1
                        yield json.dumps({"type": "error", "message": self.last_error},
                                         ensure_ascii=False)
                        return
                    for line in resp.iter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        chunk = line[5:].strip()
                        if chunk == "[DONE]":
                            break
                        try:
                            delta = json.loads(chunk)["choices"][0]["delta"].get("content", "")
                        except Exception:
                            continue
                        if delta:
                            yield json.dumps({"type": "delta", "text": delta}, ensure_ascii=False)
            self.last_latency_ms = round((time.perf_counter() - t0) * 1000, 1)
            self.last_error = None
            yield json.dumps({"type": "done", "ms": self.last_latency_ms}, ensure_ascii=False)
        except Exception as e:
            self.last_error = f"{type(e).__name__}: {str(e)[:120]}"
            self.fail_count += 1
            yield json.dumps({"type": "error", "message": self.last_error}, ensure_ascii=False)
