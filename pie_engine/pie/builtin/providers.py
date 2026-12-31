"""Optional AI models. Keys come from the environment and never reach the browser."""
import json
import os
from urllib.parse import urlparse

from pie.ai.orchestrator import AIOrchestrator
from pie.ai.providers import OpenAICompatibleProvider, ProviderUnavailable

GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai"


class LocalProvider(OpenAICompatibleProvider):
    """A model on the same machine (Ollama, llama.cpp): plain http is allowed for localhost only."""
    def __init__(self, base_url, api_key="local", timeout=60):
        if urlparse(base_url).hostname not in ("localhost", "127.0.0.1", "::1"):
            raise ValueError("A local model must be on localhost")
        self.base_url, self.api_key, self.timeout, self.transport = base_url.rstrip("/"), api_key, timeout, self._send


def from_env(env=None):
    """AIOrchestrator, or None when nothing is configured."""
    env = os.environ if env is None else env
    kind = env.get("PIE_AI_PROVIDER", "").lower()
    base, key, model = env.get("PIE_AI_BASE_URL", ""), env.get("PIE_AI_API_KEY", ""), env.get("PIE_AI_MODEL", "")
    try:
        if kind == "gemini" and key:
            return AIOrchestrator(OpenAICompatibleProvider(base or GEMINI, key), model or "gemini-2.5-flash")
        if kind == "local" and base and model:
            return AIOrchestrator(LocalProvider(base, key or "local"), model)
        if kind in ("openai", "compatible") and base and key and model:
            return AIOrchestrator(OpenAICompatibleProvider(base, key), model)
    except ValueError:
        return None
    return None


def improve(orchestrator, message, code, built_in, locale):
    """Ask the model, giving it the built-in answer. On any failure the built-in answer stands."""
    if orchestrator is None:
        return built_in
    ask = f"{message}\n\n{code}".strip()[:15000] + "\n\nReference from PIE's library (may not fit):\n" + \
          json.dumps({"reply": built_in["reply"], "code": built_in.get("code")})[:4000] + \
          "\n\nNever claim the code was run or tested."
    try:
        answer = orchestrator.respond(ask, locale=locale, max_tokens=2000)
    except (ProviderUnavailable, ValueError, OSError):
        return dict(built_in, note="The AI provider did not answer; this is the built-in result.")
    return dict(built_in, reply=answer.text, provider=answer.provider, built_in_reply=built_in["reply"],
                note="Written by an AI model. Its text has not been checked.")
