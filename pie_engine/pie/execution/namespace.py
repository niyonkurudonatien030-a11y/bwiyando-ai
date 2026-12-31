"""A sandbox made from Linux namespaces: no network, read-only system folders, a private
temporary folder, and time, memory, process and output limits. It works only where the
operating system allows unprivileged namespaces; probe() says so, and PIE keeps execution
off everywhere else."""
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

from .models import ExecutionRequest, ExecutionResult
from .sandbox import SandboxProvider, SandboxUnavailable

_SETUP = r'''
set -e
R="$1"; shift
mount -t tmpfs -o size=64m,mode=755 none "$R"
for d in usr bin sbin lib lib64; do
  if [ -L "/$d" ]; then ln -s "$(readlink /$d)" "$R/$d"
  elif [ -d "/$d" ]; then mkdir "$R/$d"; mount --rbind "/$d" "$R/$d"; mount -o remount,bind,ro "$R/$d"; fi
done
case "$PIE_NODE" in /opt/*) mkdir -p "$R$PIE_NODE"; mount --rbind "$PIE_NODE" "$R$PIE_NODE"; mount -o remount,bind,ro "$R$PIE_NODE";; esac
mkdir "$R/work" "$R/tmp" "$R/dev" "$R/etc" "$R/job"
for n in null zero urandom; do touch "$R/dev/$n"; mount --bind "/dev/$n" "$R/dev/$n"; done
[ -d /etc/alternatives ] && { mkdir "$R/etc/alternatives"; mount --bind /etc/alternatives "$R/etc/alternatives"; mount -o remount,bind,ro "$R/etc/alternatives"; }
cp "$PIE_JOB"/* "$R/job/"
echo __PIE_READY__ >&2
exec chroot "$R" /bin/sh -c "$1"
'''

_RUN = {
    "python": ("main.py", "cd /work && exec {python} -I -B /job/main.py < /job/stdin"),
    "javascript": ("main.js", "cd /work && exec node /job/main.js < /job/stdin"),
    "c": ("main.c", "cd /work && gcc -std=gnu11 -O0 /job/main.c -o /work/a.out -lm && echo __PIE_COMPILED__ >&2 && exec /work/a.out < /job/stdin"),
    "cpp": ("main.cpp", "cd /work && g++ -std=gnu++20 -O0 /job/main.cpp -o /work/a.out && echo __PIE_COMPILED__ >&2 && exec /work/a.out < /job/stdin"),
}


class NamespaceSandbox(SandboxProvider):
    def __init__(self):
        self._ok = None

    def probe(self) -> bool:
        """True only if a harmless program really runs inside the jail."""
        if self._ok is None:
            try:
                r = self.execute(ExecutionRequest("python", "import os\nprint(len(os.listdir('/work')))"))
                self._ok = r.status == "completed" and r.stdout == "0\n"
            except SandboxUnavailable:
                self._ok = False
        return self._ok

    def execute(self, request: ExecutionRequest) -> ExecutionResult:
        spec = _RUN.get(request.language.lower())
        if spec is None:
            return ExecutionResult(status="rejected", error="Language is not enabled")
        if os.name != "posix" or not shutil.which("unshare") or not shutil.which("chroot"):
            raise SandboxUnavailable("This system has no namespace support")
        import resource
        limits = request.limits
        heavy = request.language.lower() != "python"        # compilers and Node need more room
        memory = max(limits.memory_mb, 1024 if heavy else limits.memory_mb) * 1024 * 1024

        def limit():
            resource.setrlimit(resource.RLIMIT_CPU, (limits.timeout_seconds, limits.timeout_seconds + 1))
            if request.language.lower() != "javascript":
                resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
            resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 * 1024,) * 2)
            resource.setrlimit(resource.RLIMIT_NPROC, (limits.process_limit + 64,) * 2)
            resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))

        with tempfile.TemporaryDirectory(prefix="pie-run-") as top:
            job, root = os.path.join(top, "job"), os.path.join(top, "root")
            os.mkdir(job)
            os.mkdir(root)
            for name, text in ((spec[0], request.source_code), ("stdin", request.stdin)):
                with open(os.path.join(job, name), "w", encoding="utf-8") as f:
                    f.write(text)
            command = spec[1].format(python=sys.executable)
            out_path, err_path = os.path.join(top, "out"), os.path.join(top, "err")
            started, timed_out = time.monotonic(), False
            with open(out_path, "wb") as out, open(err_path, "wb") as err:
                proc = subprocess.Popen(
                    ["unshare", "-r", "-n", "-m", "-p", "-i", "-u", "-f", "--kill-child", "sh", "-c", _SETUP, "sh", root, command],
                    stdin=subprocess.DEVNULL, stdout=out, stderr=err, start_new_session=True, preexec_fn=limit,
                    env={"PATH": "/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:" + os.path.dirname(shutil.which("node") or "/usr/bin/x"),
                         "PIE_NODE": os.path.dirname(os.path.dirname(shutil.which("node") or "/usr/bin/x")),
                         "PIE_JOB": job, "HOME": "/work", "TMPDIR": "/tmp", "LANG": "C.UTF-8"})
                try:
                    proc.wait(timeout=limits.timeout_seconds + 2)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
            cap = limits.output_limit_bytes
            with open(out_path, "rb") as f:
                stdout = f.read(cap + 1)
            with open(err_path, "rb") as f:
                stderr = f.read(cap + 1)
        text_err = stderr[:cap].decode("utf-8", "replace")
        if "__PIE_READY__\n" not in text_err:
            raise SandboxUnavailable("The operating system refused to create the sandbox")
        text_err = text_err.replace("__PIE_READY__\n", "")
        compiled = None
        if request.language.lower() in ("c", "cpp"):
            compiled = "__PIE_COMPILED__" in text_err
            text_err = text_err.replace("__PIE_COMPILED__\n", "")
        duration = int((time.monotonic() - started) * 1000)
        timed_out = timed_out or (proc.returncode != 0 and duration >= limits.timeout_seconds * 1000)
        text_err = "".join(l for l in text_err.splitlines(True) if not l.startswith("unshare: "))
        return ExecutionResult(
            status="timeout" if timed_out else ("completed" if proc.returncode == 0 else "failed"),
            stdout=stdout[:cap].decode("utf-8", "replace"), stderr=text_err, exit_code=proc.returncode,
            duration_ms=duration, timed_out=timed_out,
            output_truncated=len(stdout) > cap or len(stderr) > cap,
            metadata={"sandbox": "linux-namespaces", "network": "disabled", "compiled": compiled})
