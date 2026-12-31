"""Programs built from the request's own numbers and names. Fixed recipes, not reasoning."""
import re


def _count(text, default=5):
    words = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
    m = re.search(r"\b(\d{1,3}|" + "|".join(words) + r")\b", text)
    if not m:
        return default
    n = words.get(m.group(1)) or int(m.group(1))
    return max(1, min(n, 100))


def average(text, language):
    n = _count(text)
    stdin = "".join(f"{50 + 10 * (i % 5)}\n" for i in range(n))
    avg = sum(50 + 10 * (i % 5) for i in range(n)) / n
    code = {
        "python": f'''marks = []
for i in range({n}):
    marks.append(float(input()))

print(f"Average of {n} marks: {{sum(marks) / len(marks):.2f}}")
''',
        "c": f'''#include <stdio.h>

int main(void) {{
    double mark, total = 0;
    for (int i = 0; i < {n}; i++) {{
        if (scanf("%lf", &mark) != 1) {{
            puts("Please enter a number.");
            return 1;
        }}
        total += mark;
    }}
    printf("Average of {n} marks: %.2f\\n", total / {n});
    return 0;
}}
''',
        "cpp": f'''#include <cstdio>
#include <iostream>

int main() {{
    double mark, total = 0;
    for (int i = 0; i < {n}; i++) {{
        if (!(std::cin >> mark)) {{
            std::cout << "Please enter a number.\\n";
            return 1;
        }}
        total += mark;
    }}
    std::printf("Average of {n} marks: %.2f\\n", total / {n});
}}
''',
        "javascript": f'''const lines = require("fs").readFileSync(0, "utf8").trim().split(/\\s+/);
const marks = lines.slice(0, {n}).map(Number);
if (marks.length < {n} || marks.some(Number.isNaN)) {{
  console.log("Please enter {n} numbers.");
}} else {{
  const total = marks.reduce((a, b) => a + b, 0);
  console.log(`Average of {n} marks: ${{(total / {n}).toFixed(2)}}`);
}}
''',
    }.get(language)
    if not code:
        return None
    return dict(title=f"Average of {n} marks", code=code, stdin=stdin, expected=f"Average of {n} marks: {avg:.2f}\n",
                explanation=f"Read {n} numbers, add them, then divide the total by {n}.")


def calculator(text, language):
    code = {
        "python": '''def calculate(a, op, b):
    if op == "+":
        return a + b
    if op == "-":
        return a - b
    if op == "*":
        return a * b
    if op == "/":
        if b == 0:
            raise ValueError("cannot divide by zero")
        return a / b
    raise ValueError("unknown operator")


try:
    first, op, second = input().split()
    print(f"{calculate(float(first), op, float(second)):g}")
except ValueError as error:
    print("Error:", error)
''',
        "c": '''#include <stdio.h>

int main(void) {
    double a, b, r;
    char op;
    if (scanf("%lf %c %lf", &a, &op, &b) != 3) {
        puts("Error: type something like 6 * 7");
        return 1;
    }
    switch (op) {
    case '+': r = a + b; break;
    case '-': r = a - b; break;
    case '*': r = a * b; break;
    case '/':
        if (b == 0) { puts("Error: cannot divide by zero"); return 1; }
        r = a / b;
        break;
    default:
        puts("Error: unknown operator");
        return 1;
    }
    printf("%g\\n", r);
    return 0;
}
''',
        "cpp": '''#include <iostream>

int main() {
    double a, b;
    char op;
    if (!(std::cin >> a >> op >> b)) {
        std::cout << "Error: type something like 6 * 7\\n";
        return 1;
    }
    if (op == '/' && b == 0) {
        std::cout << "Error: cannot divide by zero\\n";
        return 1;
    }
    switch (op) {
    case '+': std::cout << a + b << '\\n'; break;
    case '-': std::cout << a - b << '\\n'; break;
    case '*': std::cout << a * b << '\\n'; break;
    case '/': std::cout << a / b << '\\n'; break;
    default: std::cout << "Error: unknown operator\\n"; return 1;
    }
}
''',
        "javascript": '''function calculate(a, op, b) {
  if (op === "+") return a + b;
  if (op === "-") return a - b;
  if (op === "*") return a * b;
  if (op === "/") {
    if (b === 0) throw new Error("cannot divide by zero");
    return a / b;
  }
  throw new Error("unknown operator");
}

const [a, op, b] = require("fs").readFileSync(0, "utf8").trim().split(/\\s+/);
try {
  console.log(calculate(Number(a), op, Number(b)));
} catch (error) {
  console.log("Error:", error.message);
}
''',
    }.get(language)
    if not code:
        return None
    return dict(title="Calculator", code=code, stdin="6 * 7\n", expected="42\n",
                explanation="Read two numbers and an operator, choose the operation, and refuse division by zero.")


RECIPES = ((r"\b(average|mean)\b", average), (r"\bcalculator\b", calculator))


def build(text, language):
    for pattern, recipe in RECIPES:
        if re.search(pattern, text):
            return recipe(text, language)
    return None
