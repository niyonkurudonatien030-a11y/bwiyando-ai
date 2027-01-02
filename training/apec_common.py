"""Shared parts for the APEC data builders: the verified library, a runner, ids and writing.

Everything these scripts label is MEASURED when a compiler is available. When nothing can run, rows
are still written but carry verification:"unverified", so nobody trains a model on a guess and thinks
it was proved. That field is the difference between training data and wishful thinking.
"""
import gzip
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "pie_engine"))

from pie.builtin import library                                   # noqa: E402
from pie.apec import Apec                                         # noqa: E402
from pie.apec.ir.schema import TaskIR                             # noqa: E402
from pie.apec.planning import algorithm_planner, task_decomposer   # noqa: E402
from pie.apec.understanding import intent_parser
from pie.apec.intelligence import quality                   # noqa: E402

OUT_DIR = os.path.join(HERE, "apec_data")
SYSTEM = ("You are Bwiyando PIE, the programming engine of Bwiyando AI. You first write the task down "
          "(inputs, operations, constraints, outputs, what is missing), then you plan, then you write "
          "code, and you only say a program works when a compiler, an interpreter or a test said so. "
          "You never invent a requirement quietly: you ask, or you state the assumption.")


def new_id(*parts):
    return hashlib.sha1("||".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:12]


def core(allow_local=True):
    """An APEC instance. knowledge=None keeps the store in memory for this build."""
    return Apec(allow_local=allow_local and os.environ.get("APEC_LOCAL_EXEC", "1") == "1", knowledge=None)


def can_run(engine):
    return engine.gate.backend is not None


def ir_of(example, prompt=None):
    """The task representation of a library program, and the plan built from it."""
    text = prompt or " ".join([example["title"], example["description"], " ".join(example["keywords"])])
    ir = intent_parser.parse(text, example["code"], example["language"])
    # 'review' means " somebody handed me their program"; here the program is the material, not a review job
    ir.features = [f for f in dict.fromkeys(ir.features) if f != "review"]
    ir.assumptions = []
    ir.unknowns = []
    if example.get("stdin"):
        ir.inputs["sample_stdin"] = example["stdin"][:600]
    if example.get("expected_output"):
        ir.constraints["expected_output"] = example["expected_output"][:600]
    task_decomposer.decompose(ir)
    return ir, algorithm_planner.plan(ir)


def measure(engine, example, stdin=None):
    """Run a library program for real. None when nothing runs here."""
    if not can_run(engine):
        return None
    got = engine.gate.backend.run(example["language"], example["code"],
                                  example.get("stdin", "") if stdin is None else stdin, timeout=4)
    if got["status"] in ("unavailable", "rejected"):
        return None
    return {"status": got["status"], "exit_code": got["exit_code"], "stdout": (got["stdout"] or "")[:2000],
            "stderr": (got["stderr"] or "")[:1200], "compiled": got.get("compiled"),
            "timed_out": got.get("timed_out"), "backend": engine.gate.backend.name}


def agrees(measured, example):
    """Does the program actually print what its record claims? Only then is the record usable as truth."""
    if not measured:
        return None
    want = (example.get("expected_output") or "").strip()
    got = (measured["stdout"] or "").strip()
    if not want:
        return measured["status"] == "completed"
    return got.startswith(want[:120]) or want[:60] in got


def _plain(payload):
    """JSON-safe view of a payload, used for the row id only (code is shortened, nothing is dropped)."""
    out = {}
    for key, value in payload.items():
        if key == "messages":
            value = [m.get("content", "")[:400] for m in value]
        elif isinstance(value, str) and len(value) > 800:
            value = value[:800]
        out[key] = value
    return out


def row(task, source, rule, payload, verification):
    """House style: id/task/split/source/rule first, then the payload, then how it was proved.

    The id hashes the payload's content, not just its key names: two rows about different programs share
    the same keys, and duplicate ids silently break a training or a validation split."""
    base = {"id": new_id(task, source, rule, json.dumps(_plain(payload), sort_keys=True, ensure_ascii=False)[:6000]),
            "task": task, "split": "train", "source": source, "rule": rule, "verification": verification}
    base.update(payload)
    return base


def split_rows(rows, valid_every=5):
    """Deterministic train/valid split: every nth id-hash, so reruns give the same sets."""
    for r in rows:
        r["split"] = "valid" if int(r["id"][:4], 16) % valid_every == 0 else "train"
    return rows


def dump(name, rows, compress=True):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, name + (".jsonl.gz" if compress else ".jsonl"))
    opener = gzip.open if compress else open
    with opener(path, "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"  wrote {len(rows):5} rows -> {os.path.relpath(path, ROOT)}")
    return path


def messages(user, assistant, system=SYSTEM):
    return [{"role": "system", "content": system}, {"role": "user", "content": user},
            {"role": "assistant", "content": assistant}]


def code_of(example):
    return example["code"].strip()
