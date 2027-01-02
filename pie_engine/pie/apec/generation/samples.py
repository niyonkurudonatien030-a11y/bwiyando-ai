"""The reference oracle. These numbers come from the task representation, computed in Python by a
different route than the generated program. That is what makes a functional test mean anything."""


def numbers(text, limit=200):
    """Every number a program printed."""
    out, token = [], ""
    for ch in str(text):
        if ch.isdigit() or (token and ch == "."):
            token += ch
        elif token:
            try:
                out.append(float(token))
            except ValueError:
                pass
            token = ""
    if token:
        try:
            out.append(float(token))
        except ValueError:
            pass
    return out[:limit]


def reference(ir):
    """What the correct answer is, for the values the plan says will be typed."""
    n = int(ir.value("count", 5) or 5)
    pass_mark = float(ir.value("pass_mark", 50) or 50)
    if ir.family in ("marks_analysis", "average", "statistics"):
        values = [round(pass_mark + 10 + (i % 5) * 10, 1) for i in range(n)]
        mean = sum(values) / len(values)
        passed = [v for v in values if v >= pass_mark]
        return {"values": values, "stdin": "\n".join(str(int(v)) if v == int(v) else str(v) for v in values) + "\n",
                "average": mean, "passed": len(passed), "failed": len(values) - len(passed),
                "total": sum(values), "min": min(values), "max": max(values)}
    if ir.family == "factorial":
        k, total = 5, 1
        for i in range(2, k + 1):
            total *= i
        return {"n": k, "stdin": f"{k}\n", "result": total}
    if ir.family == "fibonacci":
        k = min(max(n, 2), 12)
        seq, a, b = [], 0, 1
        for _ in range(k):
            seq.append(a)
            a, b = b, a + b
        return {"stdin": f"{k}\n", "sequence": seq, "last": seq[-1]}
    if ir.family == "primes":
        limit = max(int(ir.value("count", 20) or 20), 10)
        sieve = [True] * (limit + 1)
        sieve[0] = sieve[1] = False
        for i in range(2, int(limit ** 0.5) + 1):
            if sieve[i]:
                for j in range(i * i, limit + 1, i):
                    sieve[j] = False
        found = [i for i, ok in enumerate(sieve) if ok]
        return {"stdin": f"{limit}\n", "primes": found, "count": len(found)}
    if ir.family == "calculator":
        return {"stdin": "6 * 7\n", "result": 42.0, "words": ["42"]}
    if ir.family == "number_base":
        return {"stdin": "10\n", "result": 1010, "words": ["1010"]}
    if ir.family == "unit_converter":
        return {"stdin": "5\n", "result": round(5 * 0.621371, 2), "words": ["3.11"]}
    if ir.family == "string_tools":
        return {"stdin": "hello world again\n", "count": 3}
    if ir.family == "search_sort":
        return {"stdin": "3 1 2\n2\n", "sorted": [1, 2, 3], "position": 1}
    if ir.family == "number_checks":
        return {"stdin": "7\n", "words": ["odd"]}
    return {"stdin": "", "words": []}


def normal_run(ir):
    """One functional case: what is typed, and what must appear in the answer."""
    ref = reference(ir)
    case = {"name": "the request itself", "stdin": ref.get("stdin", ""), "kind": "functional",
            "numbers": [], "words": list(ref.get("words", [])), "not_numbers": []}
    if ir.family in ("marks_analysis",):
        case["numbers"] = [ref["average"], float(ref["passed"])]
        case["words"] = []
    elif ir.family in ("average",):
        case["numbers"] = [ref["average"]]
    elif ir.family == "statistics":
        case["numbers"] = [ref["total"], ref["min"], ref["max"], ref["average"]]
    elif ir.family in ("factorial", "number_base", "unit_converter"):
        case["numbers"] = [float(ref["result"])]
    elif ir.family == "fibonacci":
        case["numbers"] = [float(ref["last"])]
    elif ir.family == "primes":
        case["numbers"] = [float(ref["count"])]
        case["words"] = [str(ref["primes"][-1])]
    elif ir.family in ("string_tools",):
        case["numbers"] = [float(ref["count"])]
    elif ir.family == "search_sort":
        case["numbers"] = [1.0, 2.0, 3.0]
    elif ir.family == "calculator":
        case["numbers"] = [42.0]
    elif ir.family == "number_checks":
        case["words"] = ["odd"]
    return case
