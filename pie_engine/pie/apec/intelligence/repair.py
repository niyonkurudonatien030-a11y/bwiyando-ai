"""Engine 6 (part 2): the repair. A change is offered only when the tool's own message names the
thing that is missing, and only as a small, readable edit. The loop then proves the edit helped:
if the next validation is not better, the change is thrown away."""
import re

MAX_GROWTH = 1.2
HEADER_SYNONYMS = {"<iostream.h>": "<iostream>", "<stdio.h>": None, "<string.h>": None, "<math.h>": None,
                   "<stdlib.h>": None, "<cstring>": None}
BLOCK_START = re.compile(r"^\s*(if|elif|else|for|while|def|class|try|except|finally|with)\b[^:#]*$", re.I)


def _strip_noise(code):
    """Blank out strings, comments and char literals, keeping line breaks, so scanning is safe."""
    out = []
    i, n = 0, len(code)
    while i < n:
        two = code[i:i + 2]
        if two == "//":
            j = code.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
            continue
        if two == "/*":
            j = code.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(c if c == "\n" else " " for c in code[i:j]))
            i = j
            continue
        if two == "--":
            j = code.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
            continue
        if code[i] in "\"'":
            quote, j = code[i], i + 1
            while j < n and code[j] != quote:
                j += 2 if code[j] == "\\" else 1
            j = min(j + 1, n)
            out.append(code[i] + " " * max(0, j - i - 2) + (code[i] if j - i >= 2 else ""))
            i = j
            continue
        out.append(code[i])
        i += 1
    return "".join(out)


def _lines(code):
    return code.split("\n")


def _replace_line(code, number, text):
    rows = _lines(code)
    if not 1 <= number <= len(rows):
        return None
    rows[number - 1] = text
    return "\n".join(rows)


def _needs_semicolon(row):
    """Does this line end a statement that is missing its ';' ?"""
    body = _strip_noise(row).rstrip()
    if not body:
        return False
    if re.match(r"^\s*(#|//|/\*|\})", row) and not _looks_like_initialiser(row):
        return False
    if body.endswith((";", "{", "(", ",", ":", "\\", "*/")):
        return False
    if body.endswith("}"):
        # 'int marks[5] = {1, 2};' needs the ';', a function or struct body does not
        return _looks_like_initialiser(row)
    if body.endswith("}"):
        return False
    return bool(re.match(r"^\s*(?:[A-Za-z_][\w*\s,]*)(?:\[[^\]]*\])?\s*=?[^;{}]*$", row)) or bool(
        re.match(r"^\s*(?:return|break|continue)\b[^;{}]*$", row)) or bool(re.match(r"^\s*\w+\s*\([^;{}]*\)\s*$", row))


def _looks_like_initialiser(row):
    return bool(re.match(r"^\s+[A-Za-z_][\w*\s,]*\[[^\]]*\]\s*=[^;]*\}$", row)) or bool(
        re.match(r"^\s+[A-Za-z_][\w*\s,]*\s*=\s*\{[^;]*\}$", row))


def fix_semicolon(code, diagnostic, language):
    if language not in ("c", "cpp") or not diagnostic.get("line"):
        return None
    rows = _lines(code)
    for offset in (0, -1, 1, -2):
        n = diagnostic["line"] + offset
        if not 1 <= n <= len(rows) or not _needs_semicolon(rows[n - 1]):
            continue
        return _replace_line(code, n, rows[n - 1].rstrip() + ";")
    return None


INLINE_BLOCK = re.compile(r"^(\s*[^{}]*\{\s*)([^{};]+?)\s*(\}\s*;?)$")


def fix_inline_block(code, diagnostic, language):
    """One statement on one line inside braces: 'for (...) { total += i }'.'"""
    if language not in ("c", "cpp", "javascript") or not diagnostic.get("line"):
        return None
    rows = _lines(code)
    n = diagnostic["line"]
    if not 1 <= n <= len(rows):
        return None
    m = INLINE_BLOCK.match(rows[n - 1])
    if not m:
        return None
    return _replace_line(code, n, m.group(1) + m.group(2).rstrip() + ";" + m.group(3))


def add_header(code, diagnostic, language):
    from pie.apec.intelligence.diagnosis import HEADER_OF, symbol_missing
    name, header = symbol_missing(diagnostic)
    if not header or language not in ("c", "cpp"):
        return None
    if re.search(rf"#include\s*<{re.escape(header)}>", code):
        return None
    rows = _lines(code)
    last = max((i for i, r in enumerate(rows) if r.startswith("#include")), default=-1)
    if language == "cpp" and header == "iostream" and last >= 0:
        rows.insert(last + 1, "#include <iostream>")
    else:
        rows.insert(last + 1 if last >= 0 else 0, f"#include <{header}>")
    if name in ("sqrt", "pow", "fabs", "floor", "ceil") and language == "c":
        pass            # the caller is told to link with -lm
    return "\n".join(rows)


def close_blocks(code, diagnostic, language):
    """Add the closers that really are missing at end of file (never removes anything)."""
    if language not in ("javascript", "c", "cpp"):
        return None
    plain = _strip_noise(code)
    need = []
    pairs = {"{": "}", "(": ")", "[": "]"}
    stack = []
    for ch in plain:
        if ch in pairs:
            stack.append(ch)
        elif ch in ")]}":
            if stack and pairs[stack[-1]] == ch:
                stack.pop()
    if not stack or len(stack) > 3:
        return None
    need = [pairs[s] for s in reversed(stack)]
    return code.rstrip() + "\n" + "\n".join(need) + "\n"


def un_tab(code, diagnostic, language):
    if language != "python":
        return None
    if not re.search(r"^([ ]*\t)|\t", "".join(l for l in code.split("\n") if l.startswith((" ", "\t"))), re.M):
        return None
    fixed = []
    for row in code.split("\n"):
        lead = re.match(r"[ \t]*", row).group()
        if "\t" in lead:
            row = lead.replace("\t", "    ") + row[len(lead):]
        fixed.append(row)
    return "\n".join(fixed) if "\n".join(fixed) != code else None


def add_python_import(code, diagnostic):
    from pie.apec.intelligence.diagnosis import module_missing
    name, statement = module_missing(diagnostic)
    if not name or re.search(rf"^import {name}$", code, re.M) or re.search(rf"^{name}\s*=", code, re.M):
        return None
    rows = _lines(code)
    last = -1
    for i, row in enumerate(rows):
        if re.match(r"^(import|from)\s", row):
            last = i
    start = 0
    while start < len(rows) and (not rows[start].strip() or rows[start].startswith("#") or rows[start].startswith('"""')
                                 or rows[start].count('"') == 2):
        if rows[start].startswith('"""') and rows[start].count('"""') == 1:
            break
        start += 1
    rows.insert(last + 1 if last >= 0 else start, statement)
    return "\n".join(rows)


def add_colon(code, diagnostic, language):
    if language != "python" or not diagnostic.get("line"):
        return None
    rows = _lines(code)
    for offset in (0, -1):
        n = diagnostic["line"] + offset
        if not 1 <= n <= len(rows) or not BLOCK_START.match(rows[n - 1]):
            continue
        return _replace_line(code, n, rows[n - 1].rstrip() + ":")
    return None


def py2_print(code, diagnostic, language):
    if language != "python":
        return None
    fixed, changed = [], False
    for row in code.split("\n"):
        m = re.match(r"^(\s*)print\s+(?![(=])(?![\"'].*[\"']\s*$)([^#]+?)\s*(#.*)?$", row)
        if m and not row.strip().endswith(","):
            row = f"{m.group(1)}print({m.group(2).strip()})" + (f"  {m.group(3)}" if m.group(3) else "")
            changed = True
        fixed.append(row)
    return "\n".join(fixed) if changed else None


def repair(code, language, diagnostics):
    """Offer up to three candidate programs, each carrying the single change it makes."""
    offered, seen = [], {code}
    for d in diagnostics:
        moves = {"missing-semicolon": lambda: (fix_semicolon(code, d, language) or fix_inline_block(code, d, language)),
                 "implicit-declaration": lambda: add_header(code, d, language),
                 "undeclared-identifier": lambda: add_header(code, d, language),
                 "undefined-reference": lambda: add_header(code, d, language),
                 "py-name": lambda: add_python_import(code, d),
                 "py-import": lambda: add_python_import(code, d),
                 "py-indent": lambda: un_tab(code, d),
                 "py-syntax": lambda: (add_colon(code, d, language) or py2_print(code, d, language)),
                 "py-indent-expected": lambda: add_colon(code, d, language),
                 "js-syntax": lambda: close_blocks(code, d, language),
                 "missing-brace": lambda: close_blocks(code, d, language),
                 "unbalanced-parens": lambda: close_blocks(code, d, language)}
        make = moves.get(d["kind"])
        if make is None:
            continue
        try:
            candidate = make()
        except Exception:                 # a repair that cannot be built is simply not offered
            continue
        if not candidate or candidate in seen:
            continue
        if len(candidate) > max(len(code) * MAX_GROWTH, len(code) + 80):
            continue
        seen.add(candidate)
        offered.append({"source": candidate, "rule": d["kind"], "reason": f"{d['kind']} on line {d.get('line')}: {d['message'][:120]}"})
        if len(offered) >= 3:
            break
    return offered
