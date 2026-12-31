"""Line-by-line explanation from rules. It describes what the code says, not whether it is right."""
import ast
import re

RULES = {
    "c": [(r"#include\s*<(.+?)>", "Brings in the library header {0}."), (r"\bint\s+main\b", "main: the program starts here."),
          (r"\b(printf|puts)\s*\(", "Prints text on the screen."), (r"\bscanf\s*\(|\bfgets\s*\(", "Reads input typed by the user."),
          (r"^for\b", "A counted loop: start; condition; step."), (r"^while\b", "Repeats while the condition is true."),
          (r"^if\b", "Runs the next block only if the condition is true."), (r"^(}\s*)?else\b", "Otherwise, run this block."),
          (r"^(typedef\s+)?struct\b", "Defines a structure: related values grouped together."),
          (r"\b(malloc|calloc|realloc)\b", "Asks for memory while the program runs."), (r"\bfree\s*\(", "Gives the memory back."),
          (r"\bfopen\s*\(", "Opens a file."), (r"\bfclose\s*\(", "Closes the file."), (r"^return\b", "Ends the function and gives back a value."),
          (r"^(static\s+)?(int|void|float|double|char|long|size_t)[\s*]+(\w+)\s*\(", "Defines the function {2}."),
          (r"^(const\s+)?(int|float|double|char|long|size_t)\b", "Declares a variable of type {1}.")],
    "javascript": [(r"^(const|let|var)\s+(\w+)", "Creates the name {1}."), (r"^(async\s+)?function\s+(\w+)", "Defines the function {1}."),
                   (r"^class\s+(\w+)", "Defines the class {0}."), (r"addEventListener\(\s*[\"'](\w+)", "Waits for the {0} event."),
                   (r"\bawait\b", "Waits for an asynchronous result."), (r"console\.(log|error)", "Writes to the console."),
                   (r"^if\b", "Runs only if the condition is true."), (r"^for\b|\.forEach\(|\.map\(", "Repeats for several items."),
                   (r"^return\b", "Gives back a value."), (r"^(try|catch)\b", "Handles errors.")],
    "css": [(r"^@media\b(.*)\{", "These rules apply only when{0}is true."), (r"^@keyframes\s+([\w-]+)", "Defines the animation {0}."),
            (r"^([^{}:]+|[^{}]+:[\w-]+)\s*\{", "Styles the elements matching: {0}"), (r"^([\w-]+)\s*:\s*([^;]+);?", "Sets {0} to {1}.")],
    "sql": [(r"(?i)^create\s+table\s+(\w+)", "Creates the table {0}."), (r"(?i)^create\s+(view|index)\s+(\w+)", "Creates the {0} {1}."),
            (r"(?i)^insert\s+into\s+(\w+)", "Adds rows to {0}."), (r"(?i)^select\b", "Chooses the columns to return."),
            (r"(?i)^from\s+(\w+)", "Reads from {0}."), (r"(?i)\bjoin\b", "Combines rows from two tables."), (r"(?i)^where\b", "Keeps only matching rows."),
            (r"(?i)^group\s+by\b", "Makes one group per value."), (r"(?i)^having\b", "Filters the groups."), (r"(?i)^order\s+by\b", "Sorts the result."),
            (r"(?i)^update\s+(\w+)", "Changes rows in {0}."), (r"(?i)^delete\b", "Removes rows."), (r"(?i)^(begin|commit|rollback)", "Transaction control: {0}."),
            (r"(?i)primary key", "Declares the primary key: it identifies each row.")],
    "html": [(r"(?i)^<!doctype", "Says this is an HTML5 page."), (r"(?i)^<head", "Information about the page."), (r"(?i)^<meta", "Page settings."),
             (r"(?i)^<title", "The name shown on the browser tab."), (r"(?i)^<(header|nav|main|section|article|footer)", "A semantic {0} region."),
             (r"(?i)^<(h[1-6])", "A heading ({0})."), (r"(?i)<form", "A form that collects input."), (r"(?i)<input", "An input field."),
             (r"(?i)<table", "A data table."), (r"(?i)<img", "An image; alt describes it."), (r"(?i)<a\s", "A link."), (r"(?i)<(ul|ol)", "A list.")],
}
RULES["cpp"] = [(r"std::cout", "Prints to the screen."), (r"std::cin", "Reads input."), (r"^class\s+(\w+)", "Defines the class {0}."),
                (r"\bvirtual\b", "A virtual function: subclasses can replace it."), (r"^template\b", "A template: one definition for many types."),
                (r"std::(vector|map|string)", "Uses the standard {0}."), (r"^(try|catch)\b", "Handles exceptions."),
                (r"^(public|private|protected):", "Sets who can use the following members: {0}.")] + RULES["c"]


def _python(code):
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError) as e:
        return [{"line": getattr(e, "lineno", None), "code": "", "meaning": "Python cannot read this code; fix the syntax first."}]
    say = {ast.Import: "Loads a module.", ast.ImportFrom: "Loads names from a module.", ast.Assign: "Gives a value to a name.",
           ast.AugAssign: "Updates a value.", ast.For: "Repeats once for each item.", ast.While: "Repeats while the condition is true.",
           ast.If: "Runs only if the condition is true.", ast.Return: "Gives back a value.", ast.Try: "Tries code and handles errors.",
           ast.With: "Opens something and closes it automatically.", ast.Raise: "Reports an error.", ast.Expr: "Calls a function or evaluates a value.",
           ast.Break: "Leaves the loop.", ast.Continue: "Skips to the next round."}
    lines, out = code.split("\n"), []
    for n in sorted((n for n in ast.walk(tree) if isinstance(n, ast.stmt)), key=lambda n: (n.lineno, n.col_offset)):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            meaning = f"Defines the function {n.name}(" + ", ".join(a.arg for a in n.args.args) + ")."
        elif isinstance(n, ast.ClassDef):
            meaning = f"Defines the class {n.name}."
        else:
            meaning = say.get(type(n))
        if meaning:
            out.append({"line": n.lineno, "code": lines[n.lineno - 1].strip()[:120], "meaning": meaning})
    return out[:200]


def explain(code, language):
    if language == "python":
        return _python(code)
    out = []
    for number, line in enumerate(code.split("\n"), 1):
        text = line.strip()
        for pattern, meaning in RULES.get(language, []):
            m = re.search(pattern, text)
            if m:
                out.append({"line": number, "code": text[:120], "meaning": meaning.format(*[g or "" for g in m.groups()])})
                break
        if len(out) >= 200:
            break
    return out
