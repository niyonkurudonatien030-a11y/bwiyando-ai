from dataclasses import dataclass, field
from typing import Optional

@dataclass(frozen=True)
class Message:
    role: str
    content: str

    def __post_init__(self):
        if self.role not in {"system", "user", "assistant"}:
            raise ValueError("role must be system, user, or assistant")
        if not isinstance(self.content, str):
            raise ValueError("message content must be text")

@dataclass(frozen=True)
class ModelRequest:
    messages: tuple[Message, ...]
    model: str
    temperature: float = 0.2
    max_tokens: int = 1200
    request_id: Optional[str] = None

    def __post_init__(self):
        if not self.messages:
            raise ValueError("at least one message is required")
        if not self.model.strip():
            raise ValueError("model is required")
        if not 0 <= self.temperature <= 2:
            raise ValueError("temperature must be between 0 and 2")
        if not 1 <= self.max_tokens <= 8192:
            raise ValueError("max_tokens must be between 1 and 8192")

@dataclass(frozen=True)
class ModelResponse:
    text: str
    provider: str
    model: str
    usage: dict = field(default_factory=dict)
    finish_reason: Optional[str] = None
    request_id: Optional[str] = None
