"""Google Gemini provider (REST generateContent API). The key is sent in a header, never in the URL."""

from __future__ import annotations

from app.ai.llm_client import LLMError, LLMRequest, LLMResponse
from app.ai.providers._http import post_json

BASE = "https://generativelanguage.googleapis.com/v1beta/models"


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout: float = 60.0) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def build_payload(self, req: LLMRequest) -> dict[str, object]:
        gen: dict[str, object] = {"temperature": req.temperature}
        if req.json_mode:
            gen["responseMimeType"] = "application/json"
        return {
            "systemInstruction": {"parts": [{"text": req.system}]},
            "contents": [{"role": "user", "parts": [{"text": req.user}]}],
            "generationConfig": gen,
        }

    async def complete(self, req: LLMRequest) -> LLMResponse:
        data = await post_json(
            f"{BASE}/{self.model}:generateContent",
            headers={"x-goog-api-key": self.api_key, "Content-Type": "application/json"},
            payload=self.build_payload(req),
            timeout=self.timeout,
        )
        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts)
        except (KeyError, IndexError, TypeError):
            raise LLMError("Gemini returned no content (possibly blocked by safety filters)")
        usage = data.get("usageMetadata", {})
        return LLMResponse(
            text=text,
            model=self.model,
            tokens_in=int(usage.get("promptTokenCount", 0)),
            tokens_out=int(usage.get("candidatesTokenCount", 0)),
        )
