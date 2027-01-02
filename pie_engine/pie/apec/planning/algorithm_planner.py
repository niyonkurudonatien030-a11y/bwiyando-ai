"""Engine: planning. Choses the algorithm, the data structures and — most important — the cases the
program must survive. The generator and the test engine both read this one plan."""

ALGORITHMS = {
    "marks_analysis": ("single pass accumulator then a comparison pass", ["array of marks", "running total", "list of passed names"], "O(n)"),
    "average": ("running total divided by the count", ["running total", "count"], "O(n)"),
    "statistics": ("one pass keeping total, smallest and largest", ["min", "max", "total", "count"], "O(n)"),
    "factorial": ("loop from 2 to n multiplying, or recursion when asked", ["accumulator"], "O(n)"),
    "fibonacci": ("two previous terms, updated", ["previous", "current"], "O(n)"),
    "primes": ("sieve of Eratosthenes up to n", ["boolean array"], "O(n log log n)"),
    "number_checks": ("the property test named in the request", ["the value itself"], "O(n) on the value"),
    "search_sort": ("sort first, then binary search", ["array"], "O(n log n)"),
    "string_tools": ("scan the text once", ["counter array or list"], "O(n)"),
    "matrix": ("nested loops by row and column", ["2d array"], "O(rows * cols)"),
    "number_base": ("repeated division, or the language's own formatter", ["digit array"], "O(digits)"),
    "file_records": ("structured text, one record per line", ["list of records"], "O(n)"),
    "oop_class": ("one class holding the state, methods that change it", ["class/struct"], "depends on the method"),
    "database_crud": ("plain SQL statements run in order", ["tables and rows"], "depends on the query"),
    "calculator": ("read the operands and the operator, branch on the operator", ["the two operands"], "O(1)"),
    "unit_converter": ("multiply by the exact ratio", ["the factor"], "O(1)"),
    "web_page": ("semantic HTML, one stylesheet, small script", ["files"], "n/a"),
    "general": ("read, transform, report", ["variables holding the values"], "unknown"),
}

EDGE_CASES = {
    "marks_analysis": [{"name": "empty input", "stdin": "", "kind": "graceful"},
                       {"name": "text where a number belongs", "stdin": "abc\n", "kind": "graceful"},
                       {"name": "all below the pass mark", "stdin": "10\n20\n30\n40\n45\n", "kind": "runs"},
                       {"name": "all at the pass mark", "stdin": "50\n50\n50\n50\n50\n", "kind": "runs"}],
    "average": [{"name": "empty input", "stdin": "", "kind": "graceful"},
                {"name": "not a number", "stdin": "x\n", "kind": "graceful"}],
    "statistics": [{"name": "empty input", "stdin": "", "kind": "graceful"},
                   {"name": "negative values", "stdin": "-5 -2 0 3\n", "kind": "graceful"}],
    "factorial": [{"name": "zero", "stdin": "0\n", "kind": "exact", "expect": "1"},
                  {"name": "one", "stdin": "1\n", "kind": "exact", "expect": "1"},
                  {"name": "negative", "stdin": "-3\n", "kind": "graceful"},
                  {"name": "not a number", "stdin": "six\n", "kind": "graceful"}],
    "fibonacci": [{"name": "zero terms", "stdin": "0\n", "kind": "graceful"},
                  {"name": "one term", "stdin": "1\n", "kind": "graceful"}],
    "primes": [{"name": "below two", "stdin": "1\n", "kind": "graceful"},
               {"name": "small limit", "stdin": "20\n", "kind": "graceful"}],
    "number_checks": [{"name": "zero", "stdin": "0\n", "kind": "graceful"}],
    "search_sort": [{"name": "empty list", "stdin": "\n", "kind": "graceful"},
                    {"name": "value not present", "stdin": "3 1 2\n9\n", "kind": "graceful"}],
    "string_tools": [{"name": "empty text", "stdin": "\n", "kind": "graceful"}],
    "matrix": [{"name": "empty grid", "stdin": "\n", "kind": "graceful"}],
    "number_base": [{"name": "zero", "stdin": "0\n", "kind": "graceful"}],
    "file_records": [{"name": "no data written", "stdin": "", "kind": "graceful"}],
    "oop_class": [{"name": "default object", "stdin": "", "kind": "graceful"}],
    "database_crud": [{"name": "select with no match", "stdin": "", "kind": "graceful"}],
    "calculator": [{"name": "divide by zero", "stdin": "6 / 0\n", "kind": "graceful"},
                   {"name": "unknown operator", "stdin": "6 ? 7\n", "kind": "graceful"},
                   {"name": "letters", "stdin": "a + b\n", "kind": "graceful"}],
    "unit_converter": [{"name": "negative measure", "stdin": "-5\n", "kind": "graceful"}],
    "web_page": [],
    "general": [{"name": "empty input", "stdin": "", "kind": "graceful"}],
}

INVARIANTS = {
    "marks_analysis": "the average is between the smallest and the largest mark; passed + failed = the number of students",
    "average": "the average lies between the smallest and the largest value",
    "factorial": "n! is a whole number and 0! equals 1",
    "primes": "every reported number is divisible only by 1 and itself",
    "calculator": "division by zero is refused, never printed as a result",
    "search_sort": "the sorted list holds exactly the values that went in",
}


def plan(ir):
    """The engineering plan: what the program does, what it holds, and what it must survive."""
    algorithm, structures, complexity = ALGORITHMS.get(ir.family, ALGORITHMS["general"])
    return {"family": ir.family,
            "language": ir.language,
            "algorithm": algorithm,
            "data_structures": list(structures),
            "complexity": complexity,
            "invariant": INVARIANTS.get(ir.family, "the program finishes and says something useful"),
            "edge_cases": [dict(c) for c in EDGE_CASES.get(ir.family, EDGE_CASES["general"])],
            "normal": _normal_case(ir),
            "review": "review" in ir.features,
            "recursion": "recursion" in ir.features and ir.family in ("factorial", "fibonacci"),
            "report_fields": list(ir.outputs)}


def _normal_case(ir):
    """The run that proves the program answers the real question."""
    from pie.apec.generation import samples
    if "review" in ir.features:      # somebody else's program: prove it runs, do not demand our numbers
        return {"name": "the request itself", "stdin": "", "kind": "runs", "numbers": [], "words": []}
    return samples.normal_run(ir)
