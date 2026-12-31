"""Runs one check in its own process with memory and CPU limits: python worker.py < request.json"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import checks  # noqa: E402

if __name__ == "__main__":
    try:
        import resource
        if sys.argv[1:] != ["node"]:        # Node reserves a very large address space
            resource.setrlimit(resource.RLIMIT_AS, (1024 ** 3, 1024 ** 3))
        resource.setrlimit(resource.RLIMIT_CPU, (15, 15))
        resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 ** 2,) * 2)
    except (ImportError, ValueError, OSError):
        pass
    req = json.load(sys.stdin)
    if req.get("sql_output"):
        checked, printed = checks.run_sql(req["code"])
        print(json.dumps({"check": checked, "output": printed}))
    else:
        print(json.dumps({"check": checks.check(req["code"], req["language"])}))
