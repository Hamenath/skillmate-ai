"""OpenAI-compatible Chat Completions provider (also works with Azure/OpenRouter-style base URLs)."""

from __future__ import annotations

from app.ai.llm_client import LLMError, LLMRequest, LLMResponse
from app.ai.providers._http import post_json


class OpenAIProvider:
    name = "openai"

    def __init__(
        self, api_key: str, model: str, base_url: str = "https://api.openai.com/v1", timeout: float = 60.0
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def build_payload(self, req: LLMRequest) -> dict[str, object]:
        payload: dict[str, object] = {
            "model": self.model,
            "temperature": req.temperature,
            "messages": [{"role": "system", "content": req.system}, {"role": "user", "content": req.user}],
        }
        if req.json_mode:
            payload["response_format"] = {"type": "json_object"}
        return payload

    async def complete(self, req: LLMRequest) -> LLMResponse:
        data = await post_json(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            payload=self.build_payload(req),
            timeout=self.timeout,
        )
        try:
            text = data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError):
            raise LLMError("OpenAI returned no content")
        usage = data.get("usage", {})
        return LLMResponse(
            text=text,
            model=data.get("model", self.model),
            tokens_in=int(usage.get("prompt_tokens", 0)),
            tokens_out=int(usage.get("completion_tokens", 0)),
        )
