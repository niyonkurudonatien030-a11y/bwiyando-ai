"""Where a program is really run. Fail-closed in this order: Linux namespaces, then a pinned Docker
image, then (only if the owner switches it on) a limited local process. If none works, nothing runs
and the answer says so."""
import json
import os
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import time

TIMEOUT = 8
OUTPUT_CAP = 16_384
MEMORY_BYTES = 512 * 1024 * 1024
RUNNERS = {
    "python": ("main.py", [sys.executable, "-I", "-B", "main.py"]),
    "javascript": ("main.js", ["node", "main.js"]),
    "c": ("main.c", None),
    "cpp": ("main.cpp", None),
}
COMPILE = {"c": ["gcc", "-std=gnu11", "-O0", "main.c", "-o", "main", "-lm"],
           "cpp": ["g++", "-std=gnu++20", "-O0", "main.cpp", "-o", "main"]}


class NoBackend(RuntimeError):
    pass


def _empty():
    return {"ran": False, "compiled": None, "status": "unavailable", "stdout": "", "stderr": "",
            "exit_code": None, "timed_out": False, "backend": None, "duration_ms": 0, "error": None}


class Backend:
    name = "base"
    languages = tuple(RUNNERS)

    def available(self):
        raise NotImplementedError

    def run(self, language, source, stdin=""):
        raise NotImplementedError

    def probe(self, language="python"):
        """True only when a harmless program really ran and came back."""
        try:
            got = self.run(language, "print(40 + 2)\n" if language == "python" else 'console.log(42)\n')
            return bool(got["ran"]) and "42" in got["stdout"]
        except Exception:               # a jail that cannot be built is simply not available
            return False


class NamespaceBackend(Backend):
    """Adapts PIE's own unprivileged-namespace jail: no network, read-only system folders."""
    name = "linux-namespaces"

    def __init__(self):
        self._inner = None

    def _sandbox(self):
        if self._inner is None:
            from pie.execution.namespace import NamespaceSandbox
            self._inner = NamespaceSandbox()
        return self._inner

    def available(self):
        try:
            return self._sandbox().probe()
        except Exception:
            return False

    def run(self, language, source, stdin="", timeout=None):
        from pie.execution.models import ExecutionLimits, ExecutionRequest
        from pie.execution.sandbox import SandboxUnavailable
        try:
            limits = ExecutionLimits(timeout_seconds=max(1, min(int(timeout or 5), 60)))
            r = self._sandbox().execute(ExecutionRequest(language, source, stdin=stdin, limits=limits))
        except (SandboxUnavailable, ValueError) as e:
            return dict(_empty(), error=str(e))
        return {"ran": r.status == "completed", "compiled": r.metadata.get("compiled"), "status": r.status,
                "stdout": r.stdout, "stderr": r.stderr, "exit_code": r.exit_code, "timed_out": r.timed_out,
                "backend": self.name, "duration_ms": r.duration_ms, "error": None}


class DockerBackend(Backend):
    """PIE's Docker adapter, with images pinned by digest in PIE_APEC_DOCKER_IMAGES."""
    name = "docker"

    def __init__(self, images=None):
        raw = images or os.environ.get("PIE_APEC_DOCKER_IMAGES", "")
        self._inner = None
        try:
            mapping = json.loads(raw) if raw else {}
        except ValueError:
            mapping = {}
        self.images = {k: v for k, v in mapping.items() if isinstance(v, str) and "@sha256:" in v}
        if len(self.images) < 4 and mapping:
            self.images = {}
        self.error = None if self.images else "no images pinned by sha256 digest in PIE_APEC_DOCKER_IMAGES"

    def available(self):
        return bool(self.images) and shutil.which("docker") is not None

    def run(self, language, source, stdin="", timeout=None):
        if not self.available():
            return dict(_empty(), error=self.error)
        from pie.execution.models import ExecutionLimits, ExecutionRequest
        from pie.execution.sandbox import DockerSandbox, SandboxUnavailable
        if self._inner is None:
            self._inner = DockerSandbox(self.images)
        try:
            limits = ExecutionLimits(timeout_seconds=max(1, min(int(timeout or 5), 60)))
            r = self._inner.execute(ExecutionRequest(language, source, stdin=stdin, limits=limits))
        except (SandboxUnavailable, ValueError, OSError) as e:
            return dict(_empty(), error=str(e))
        return {"ran": r.status == "completed", "compiled": r.metadata.get("compiled"), "status": r.status,
                "stdout": r.stdout, "stderr": r.stderr, "exit_code": r.exit_code, "timed_out": r.timed_out,
                "backend": self.name, "duration_ms": r.duration_ms, "error": None}


class DevRlimitBackend(Backend):
    """The owner's own machine, for development. Untrusted code must NOT be sent here: it only
    limits time, memory, files and processes, it does not isolate the network or the filesystem.
    Construction has to be asked for twice: allow=True and APEC_LOCAL_EXEC=1."""
    name = "local-limited"

    def __init__(self, allow=False):
        self.allowed = bool(allow) and os.environ.get("APEC_LOCAL_EXEC") == "1"

    def available(self):
        return self.allowed

    def _limits(self, wide_address_space=False, seconds=TIMEOUT):
        def apply():
            os.setsid()
            for kind, value in ((resource.RLIMIT_CPU, (seconds, seconds + 1)),
                                (resource.RLIMIT_FSIZE, (8 * 1024 * 1024,) * 2),
                                (resource.RLIMIT_NOFILE, (64, 64))):
                try:
                    resource.setrlimit(kind, value)
                except (ValueError, OSError):
                    pass
            if not wide_address_space:                 # Node reserves a very large address space
                try:
                    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))
                except (ValueError, OSError):
                    pass
        return apply

    def run(self, language, source, stdin="", timeout=None):
        if not self.allowed:
            return dict(_empty(), error="local execution is switched off (set APEC_LOCAL_EXEC=1 to allow it for yourself)")
        spec = RUNNERS.get(language)
        if spec is None:
            return dict(_empty(), error=f"{language} is not run here")
        seconds = max(1, min(int(timeout or TIMEOUT), 30))
        name, command = spec
        with tempfile.TemporaryDirectory(prefix="apec-run-") as tmp:
            with open(os.path.join(tmp, name), "w", encoding="utf-8") as f:
                f.write(source)
            compiled = None
            if language in COMPILE:
                if not shutil.which(COMPILE[language][0]):
                    return dict(_empty(), error=COMPILE[language][0] + " is not installed")
                started = time.monotonic()
                build = self._spawn(COMPILE[language], tmp, wide=False, seconds=seconds)
                out, err, timed_out, code = build
                compiled = code == 0 and not timed_out
                if not compiled:
                    return {"ran": False, "compiled": False, "status": "compile-failed", "stdout": out,
                            "stderr": err, "exit_code": code, "timed_out": timed_out, "backend": self.name,
                            "duration_ms": int((time.monotonic() - started) * 1000), "error": None}
                command = [os.path.join(tmp, "main")]
            started = time.monotonic()
            wide = language == "javascript"
            out, err, timed_out, code = self._spawn(command, tmp, stdin, wide, seconds)
            status = "timeout" if timed_out else ("completed" if code == 0 else "failed")
            return {"ran": code == 0 and not timed_out, "compiled": compiled, "status": status, "stdout": out,
                    "stderr": err, "exit_code": code, "timed_out": timed_out, "backend": self.name,
                    "duration_ms": int((time.monotonic() - started) * 1000), "error": None}

    def _spawn(self, command, cwd, stdin="", wide=False, seconds=TIMEOUT):
        env = {"PATH": os.environ.get("PATH", ""), "HOME": cwd, "TMPDIR": cwd, "LANG": "C.UTF-8"}
        try:
            proc = subprocess.Popen(command, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, env=env,
                                    preexec_fn=self._limits(wide, seconds))
        except OSError as e:
            return "", str(e), False, 127
        try:
            out, err = proc.communicate(input=stdin, timeout=seconds + 3)
            timed_out = False
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except OSError:
                proc.kill()
            out, err = proc.communicate()
        return (out or "")[:OUTPUT_CAP], (err or "")[:OUTPUT_CAP], timed_out, proc.returncode


def choose(prefer=None, allow_local=False):
    """(backend, notes). None when nothing real is available — APEC then says it did not run anything."""
    backends = {"namespace": NamespaceBackend(), "docker": DockerBackend(), "local": DevRlimitBackend(allow_local)}
    order = ([prefer] if prefer else []) + [k for k in ("namespace", "docker", "local") if k != prefer]
    notes = []
    for key in order:
        candidate = backends.get(key)
        if candidate is None:
            continue
        if candidate.available() and candidate.probe():
            return candidate, notes + [f"execution backend: {candidate.name}"]
        notes.append(f"{candidate.name}: not usable here")
    return None, notes
