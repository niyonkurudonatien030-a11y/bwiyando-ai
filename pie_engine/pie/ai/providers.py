"""Model provider contracts. HTTP transport is injected to keep dependencies optional."""
from abc import ABC, abstractmethod
import json
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from .types import ModelRequest, ModelResponse

class ProviderUnavailable(RuntimeError):
    pass

class ModelProvider(ABC):
    @abstractmethod
    def generate(self, request: ModelRequest) -> ModelResponse:
        raise NotImplementedError

class StaticProvider(ModelProvider):
    """Deterministic provider for tests and offline demonstrations."""
    def __init__(self, response="PIE demo response"):
        self.response = response

    def generate(self, request):
        return ModelResponse(
            text=self.response, provider="static", model=request.model,
            request_id=request.request_id
        )

class OpenAICompatibleProvider(ModelProvider):
    """Minimal chat-completions adapter for compatible services.

    The API key is read from server configuration and never included in client payloads.
    """
    def __init__(self, base_url, api_key, timeout=30, transport=None):
        if not base_url.startswith("https://"):
            raise ValueError("Provider base_url must use HTTPS")
        if not api_key:
            raise ValueError("Provider API key is required")
        if not 1 <= timeout <= 120:
            raise ValueError("timeout must be between 1 and 120 seconds")
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.transport = transport or self._send

    def _send(self, url, headers, body):
        req = Request(url, data=body, headers=headers, method="POST")
        with urlopen(req, timeout=self.timeout) as response:
            return response.read(2_000_000).decode("utf-8")

    def generate(self, request):
        payload = {
            "model": request.model,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }
        try:
            raw = self.transport(
                self.base_url + "/chat/completions",
                {"Authorization": "Bearer " + self.api_key,
                 "Content-Type": "application/json"},
                json.dumps(payload).encode("utf-8")
            )
            data = json.loads(raw)
            text = data["choices"][0]["message"]["content"]
            usage = data.get("usage") or {}
            finish = data["choices"][0].get("finish_reason")
            return ModelResponse(
                text=str(text), provider="openai-compatible", model=request.model,
                usage=usage, finish_reason=finish, request_id=request.request_id
            )
        except (HTTPError, URLError, TimeoutError, OSError, ValueError, KeyError, IndexError) as exc:
            raise ProviderUnavailable("AI provider request failed") from exc
