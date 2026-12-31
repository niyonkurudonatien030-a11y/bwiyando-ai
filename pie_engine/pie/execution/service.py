from .models import ExecutionRequest, ExecutionResult
from .sandbox import SandboxProvider, SandboxUnavailable

class ExecutionService:
    """Application boundary: no implicit or local execution fallback."""
    def __init__(self, sandbox: SandboxProvider | None = None, enabled: bool = False):
        self.sandbox = sandbox
        self.enabled = enabled

    def execute(self, request: ExecutionRequest) -> ExecutionResult:
        if not self.enabled:
            return ExecutionResult(status="disabled", error="Code execution is disabled by configuration")
        if self.sandbox is None:
            return ExecutionResult(status="unavailable", error="No isolated sandbox provider is configured")
        try:
            return self.sandbox.execute(request)
        except SandboxUnavailable as exc:
            return ExecutionResult(status="unavailable", error=str(exc))
