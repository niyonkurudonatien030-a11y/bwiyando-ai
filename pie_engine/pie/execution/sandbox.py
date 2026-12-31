"""Fail-closed sandbox provider and hardened Docker adapter.

Docker images must be pre-provisioned by an operator and pinned by immutable digest.
No image pull, network access, privileged mode, host socket, or arbitrary client command.
"""
from __future__ import annotations
from abc import ABC, abstractmethod
from pathlib import Path
import subprocess
import tempfile
import time
import uuid
from typing import Mapping

from .models import ExecutionRequest, ExecutionResult
from .languages import LANGUAGES

class SandboxUnavailable(RuntimeError):
    pass

class SandboxProvider(ABC):
    @abstractmethod
    def execute(self, request: ExecutionRequest) -> ExecutionResult:
        raise NotImplementedError

class DockerSandbox(SandboxProvider):
    def __init__(self, images: Mapping[str, str], docker_binary: str = "docker"):
        self.images = dict(images)
        self.docker_binary = docker_binary
        required = {spec.image_key for spec in LANGUAGES.values()}
        missing = required - self.images.keys()
        if missing:
            raise ValueError(f"Missing configured sandbox images: {sorted(missing)}")
        for key, image in self.images.items():
            if "@sha256:" not in image:
                raise ValueError(f"Image {key!r} must be pinned by sha256 digest")

    def execute(self, request: ExecutionRequest) -> ExecutionResult:
        spec = LANGUAGES.get(request.language.lower())
        if spec is None:
            return ExecutionResult(status="rejected", error="Language is not enabled")
        image = self.images[spec.image_key]
        started = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="pie-job-") as tmp:
            root = Path(tmp)
            source_path = root / ("main" + spec.extension)
            source_path.write_text(request.source_code, encoding="utf-8")
            source_path.chmod(0o444)

            # stdin is passed through a temporary file, not interpolated into a shell command.
            input_path = root / "stdin.txt"
            input_path.write_text(request.stdin, encoding="utf-8")
            input_path.chmod(0o444)

            name = "pie-" + uuid.uuid4().hex
            command = [
                self.docker_binary, "run", "--rm", "-i", "--pull=never", "--name", name,
                "--network=none", "--read-only",
                "--memory", f"{request.limits.memory_mb}m",
                "--memory-swap", f"{request.limits.memory_mb}m",
                "--cpus", str(request.limits.cpu_count),
                "--pids-limit", str(request.limits.process_limit),
                "--cap-drop=ALL", "--security-opt=no-new-privileges",
                "--user=65534:65534",
                "--tmpfs", f"/tmp:rw,exec,nosuid,nodev,size=64m",
                "--mount", f"type=bind,src={root},dst=/workspace,readonly",
                "--workdir=/workspace",
                image,
                *spec.command,
            ]
            try:
                proc = subprocess.Popen(
                    command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE, text=False, close_fds=True
                )
                try:
                    out, err = proc.communicate(
                        input=request.stdin.encode("utf-8"),
                        timeout=request.limits.timeout_seconds
                    )
                    timed_out = False
                except subprocess.TimeoutExpired:
                    # killing the client alone would leave the container running
                    subprocess.run([self.docker_binary, "kill", name], capture_output=True, check=False)
                    proc.kill()
                    out, err = proc.communicate()
                    timed_out = True
            except FileNotFoundError:
                raise SandboxUnavailable("Docker runtime is not installed or not on PATH")
            except OSError as exc:
                raise SandboxUnavailable(f"Could not start sandbox runtime: {exc}") from exc

            cap = request.limits.output_limit_bytes
            truncated = len(out) > cap or len(err) > cap
            out = out[:cap]
            err = err[:cap]
            duration = int((time.monotonic() - started) * 1000)
            return ExecutionResult(
                status="timeout" if timed_out else ("completed" if proc.returncode == 0 else "failed"),
                stdout=out.decode("utf-8", errors="replace"),
                stderr=err.decode("utf-8", errors="replace"),
                exit_code=proc.returncode,
                duration_ms=duration,
                timed_out=timed_out,
                output_truncated=truncated,
                metadata={"sandbox": "docker", "network": "disabled", "image_key": spec.image_key},
            )
