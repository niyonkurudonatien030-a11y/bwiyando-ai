from .types import Message, ModelRequest
from .providers import ModelProvider, ProviderUnavailable

SUPPORTED_LOCALES = {"en", "rw", "fr", "sw"}

SYSTEM_CONTEXT = {
    "en": "You are BWIYANDO AI, a careful programming assistant. Explain assumptions and uncertainty.",
    "rw": "Uri umufasha wa porogaramu wa BWIYANDO AI. Sobanura ibyo uzi n'ibyo utizeye.",
    "fr": "Vous êtes l'assistant de programmation BWIYANDO AI. Expliquez vos hypothèses et incertitudes.",
    "sw": "Wewe ni msaidizi wa programu wa BWIYANDO AI. Eleza mawazo na kutokuwa na uhakika.",
}

class AIOrchestrator:
    def __init__(self, provider: ModelProvider, model: str, max_history=20):
        if not model.strip():
            raise ValueError("model is required")
        if not 1 <= max_history <= 100:
            raise ValueError("max_history must be between 1 and 100")
        self.provider = provider
        self.model = model
        self.max_history = max_history

    def respond(self, user_text, history=(), locale="en", temperature=0.2, max_tokens=1200):
        if locale not in SUPPORTED_LOCALES:
            locale = "en"
        if not isinstance(user_text, str) or not user_text.strip():
            raise ValueError("user_text is required")
        if len(user_text) > 20_000:
            raise ValueError("user_text exceeds 20000 characters")
        clean_history = []
        for item in list(history)[-self.max_history:]:
            if isinstance(item, Message) and item.role in {"user", "assistant"}:
                clean_history.append(item)
        messages = [Message("system", SYSTEM_CONTEXT[locale]), *clean_history,
                    Message("user", user_text)]
        request = ModelRequest(
            messages=tuple(messages), model=self.model,
            temperature=temperature, max_tokens=max_tokens
        )
        return self.provider.generate(request)
