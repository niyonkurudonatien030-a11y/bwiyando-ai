"""The IR is checked before any code is written. A bad plan must fail here, not in the compiler."""
from pie.apec.ir.schema import FAMILIES, FEATURES, LANGUAGES, TaskIR

TYPES = {"key": str, "family": str, "title": str, "language": str, "locale": str,
         "inputs": dict, "operations": list, "constraints": dict, "outputs": list,
         "assumptions": list, "unknowns": list, "features": list, "goal": str, "raw": str}

# Kept for reference and for anyone who wants to validate an IR outside Python.
JSON_SCHEMA = {
    "title": "bwiyando.apec.task_ir",
    "required": ["family", "language", "operations", "outputs"],
    "properties": {
        "family": {"enum": list(FAMILIES)},
        "language": {"enum": list(LANGUAGES)},
        "inputs": {"type": "object"},
        "operations": {"type": "array", "items": {"type": "string"}, "minItems": 1},
        "constraints": {"type": "object"},
        "outputs": {"type": "array", "items": {"type": "string"}, "minItems": 1},
        "assumptions": {"type": "array", "items": {"type": "object",
                        "required": ["field", "value", "reason"], "properties": {
                            "field": {"type": "string"}, "reason": {"type": "string"},
                            "source": {"enum": ["user", "default", "inferred"]}}}},
        "unknowns": {"type": "array", "items": {"type": "object",
                     "required": ["field", "question"], "properties": {
                         "field": {"type": "string"}, "question": {"type": "string"},
                         "blocking": {"type": "boolean"}, "default": {}}}},
    },
}

MAX_LEN = {"key": 96, "family": 40, "title": 200, "goal": 600, "raw": 20000, "language": 20, "locale": 8}


def check(data):
    """(ok, findings) for a raw IR dict. level is error (fix it) or style (say it out loud)."""
    found = []
    if not isinstance(data, dict):
        return False, [{"level": "error", "message": "The task representation must be an object."}]
    for field in ("family", "language"):
        if not str(data.get(field, "")).strip():
            found.append({"level": "error", "message": f"The IR has no {field}."})
    for field, kind in TYPES.items():
        if field in data and not isinstance(data[field], kind):
            found.append({"level": "error", "message": f"IR field '{field}' must be {kind.__name__}."})
    for field, limit in MAX_LEN.items():
        if isinstance(data.get(field), str) and len(data[field]) > limit:
            found.append({"level": "error", "message": f"IR field '{field}' is longer than {limit} characters."})
    if data.get("family") and data["family"] not in FAMILIES:
        found.append({"level": "error", "message": f"Unknown task family '{data['family']}'."})
    if data.get("language") and data["language"] not in LANGUAGES:
        found.append({"level": "error", "message": f"APEC cannot write {data.get('language')} yet."})
    ops = data.get("operations") or []
    if not ops:
        found.append({"level": "error", "message": "The IR has no operations: what must the program do?"})
    if len(ops) > 40:
        found.append({"level": "error", "message": "More than 40 operations: split this into smaller tasks."})
    if not data.get("outputs"):
        found.append({"level": "error", "message": "The IR has no outputs, so nothing can be tested."})
    for a in data.get("assumptions") or []:
        if not isinstance(a, dict) or not a.get("field") or "value" not in a:
            found.append({"level": "error", "message": "Every assumption needs a field, a value and a reason."})
        elif not a.get("reason"):
            found.append({"level": "style", "message": f"The assumption about '{a.get('field')}' has no reason."})
    for u in data.get("unknowns") or []:
        if not isinstance(u, dict) or not u.get("field"):
            found.append({"level": "error", "message": "Every unknown needs the field it is about."})
        elif u.get("blocking") and not u.get("question") and u.get("default") is None:
            found.append({"level": "error",
                          "message": f"'{u['field']}' is blocking but has neither a question nor a default."})
    for f in data.get("features") or []:
        if f not in FEATURES:
            found.append({"level": "style", "message": f"Feature '{f}' is not a known APEC feature."})
    try:
        count = int(str(data.get("inputs", {}).get("count", data.get("constraints", {}).get("count", 1))))
        if not 1 <= count <= 10000:
            found.append({"level": "error", "message": "The number of items must be between 1 and 10000."})
    except (TypeError, ValueError):
        pass
    return not any(f["level"] == "error" for f in found), found


def require(ir):
    """Raise when the IR itself is broken. Every APEC entry point calls this first."""
    if not isinstance(ir, TaskIR):
        raise ValueError("an TaskIR is required")
    ok, found = check(ir.to_dict())
    if not ok:
        raise ValueError("invalid task representation: " + "; ".join(f["message"] for f in found[:4]))
    return ir
