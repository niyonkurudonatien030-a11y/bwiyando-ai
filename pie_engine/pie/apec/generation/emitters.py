"""Engine 4: code written from the plan. Every emitter takes the IR and returns
{language: source}. The numbers inside the code are the IR's numbers, so the program and the tests
can never disagree about what was asked.

These are real programs: they refuse bad input, they exit politely on empty input, and they say
what they assumed. An emitter only claims a language it actually writes.
"""


def _int(value, default):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def count_of(ir, default=5):
    return max(1, min(_int(ir.value("count", default), default), 100))


def pass_mark(ir):
    return _int(ir.value("pass_mark", 50), 50)


def max_value(ir):
    return _int(ir.value("max_value", 100), 100)


def precision(ir):
    return max(0, min(_int(ir.value("precision", 2), 2), 6))


def emit_average(ir, analysis=False):
    """Average, and (when the task asks) who reached the pass mark."""
    n, pm, top, dp = count_of(ir), pass_mark(ir), max_value(ir), precision(ir)
    fmt = f"%.{dp}f"
    out = {}
    out["python"] = f'''"""Average of {n} marks{", and who passed" if analysis else ""}."""

COUNT = {n}
PASS_MARK = {pm}
SCALE = {top}
PLACES = {dp}


def read_marks(count):
    """Read marks, refuse anything that is not a mark, and stop politely on empty input."""
    marks = []
    for _ in range(count):
        try:
            raw = input()
        except EOFError:
            print("Fewer than " + str(count) + " marks were given.")
            break
        try:
            value = float(raw)
        except ValueError:
            print("Please enter a number, for example 74")
            raise SystemExit(1)
        if not 0 <= value <= SCALE:
            print("A mark must be between 0 and " + str(SCALE))
            raise SystemExit(1)
        marks.append(value)
    return marks


marks = read_marks(COUNT)
if not marks:
    print("No marks were given, so there is nothing to calculate.")
    raise SystemExit(1)

average = sum(marks) / len(marks)
print(f"Average of {{len(marks)}} marks: {{average:.{dp}f}}")
'''
    if analysis:
        out["python"] += f'''
passed = [m for m in marks if m >= PASS_MARK]
failed = [m for m in marks if m < PASS_MARK]
print("Students who passed: " + str(len(passed)))
print("Students who failed: " + str(len(failed)))
print("Passed marks: " + (", ".join(f"{{m:g}}" for m in passed) if passed else "none"))
'''
    out["c"] = f'''#include <stdio.h>

#define COUNT {n}
#define PASS_MARK {pm}
#define SCALE {top}

int main(void) {{
    double marks[COUNT], total = 0.0, average;
    int i, passed = 0, n = 0;

    for (i = 0; i < COUNT; i++) {{
        if (scanf("%lf", &marks[n]) != 1) {{
            puts("Please enter a number, for example 74");
            return 1;
        }}
        if (marks[n] < 0 || marks[n] > SCALE) {{
            printf("A mark must be between 0 and %d\\n", SCALE);
            return 1;
        }}
        total += marks[n];
        if (marks[n] >= PASS_MARK) {{
            passed++;
        }}
        n++;
    }}
    if (n == 0) {{
        puts("No marks were given, so there is nothing to calculate.");
        return 1;
    }}
    average = total / n;
    printf("Average of %d marks: {fmt}\\n", n, average);
'''
    if analysis:
        out["c"] += f'''    printf("Students who passed: %d\\n", passed);
    printf("Students who failed: %d\\n", n - passed);
    printf("Passed marks:");
    for (i = 0; i < n; i++) {{
        if (marks[i] >= PASS_MARK) {{
            printf(" %.0f", marks[i]);
        }}
    }}
    printf("\\n");
'''
    out["c"] += "    return 0;\n}\n"
    out["cpp"] = out["c"].replace("#include <stdio.h>", '#include <cstdio>\n#include <iostream>')
    out["cpp"] = out["cpp"].replace('if (scanf("%lf", &marks[n]) != 1)', "if (!(std::cin >> marks[n]))")
    out["javascript"] = f'''// Average of {n} marks read from standard input.
const fs = require("fs");

const COUNT = {n};
const PASS_MARK = {pm};
const SCALE = {top};
const PLACES = {dp};

const tokens = fs.readFileSync(0, "utf8").trim().split(/\\s+/).filter(Boolean);
if (tokens.length < COUNT) {{
  console.log("Fewer than " + COUNT + " marks were given.");
  process.exit(1);
}}
const marks = tokens.slice(0, COUNT).map(Number);
if (marks.some((m) => Number.isNaN(m))) {{
  console.log("Please enter a number, for example 74");
  process.exit(1);
}}
if (marks.some((m) => m < 0 || m > SCALE)) {{
  console.log("A mark must be between 0 and " + SCALE);
  process.exit(1);
}}
const average = marks.reduce((a, b) => a + b, 0) / marks.length;
console.log("Average of " + marks.length + " marks: " + average.toFixed(PLACES));
'''
    if analysis:
        out["javascript"] += '''const passed = marks.filter((m) => m >= PASS_MARK);
console.log("Students who passed: " + passed.length);
console.log("Students who failed: " + (marks.length - passed.length));
console.log("Passed marks: " + (passed.length ? passed.join(", ") : "none"));
'''
    return out


def emit_factorial(ir):
    n = max(0, min(_int(ir.value("count", 5), 5), 20))
    rec = "recursion" in ir.features
    py = f'''"""{n}! computed exactly, with the input checked."""

def factorial(value):
    """0! is 1. A negative number has no factorial."""
    if value < 0:
        raise ValueError("factorial is not defined for a negative number")
    if value <= 1:
        return 1
    return value * factorial(value - 1) if {rec!r} else _loop(value)


def _loop(value):
    total = 1
    for i in range(2, value + 1):
        total *= i
    return total


try:
    raw = input("Enter a whole number: ").strip()
except EOFError:
    raw = ""
if not raw or not raw.lstrip("-").isdigit():
    print("Please enter a whole number, for example {n}")
    raise SystemExit(1)
k = int(raw)
if k < 0:
    print("A factorial needs a number of 0 or more.")
    raise SystemExit(1)
if k > {max(n, 20)}:
    print("That number is too large to show here; try 20 or less.")
    raise SystemExit(1)
print(f"{{k}}! = {{factorial(k)}}")
'''
    c = f'''#include <stdio.h>

int main(void) {{
    long long value, total = 1;

    if (scanf("%lld", &value) != 1) {{
        puts("Please enter a whole number, for example {n}");
        return 1;
    }}
    if (value < 0) {{
        puts("A factorial needs a number of 0 or more.");
        return 1;
    }}
    if (value > 20) {{
        puts("That number is too large for long long; try 20 or less.");
        return 1;
    }}
    for (long long i = 2; i <= value; i++) {{
        total *= i;
    }}
    printf("%lld! = %lld\\n", value, total);
    return 0;
}}
'''
    js = f'''// {n}! with the input checked.
const fs = require("fs");

const raw = fs.readFileSync(0, "utf8").trim();
if (!/^-?\\d+$/.test(raw)) {{
  console.log("Please enter a whole number, for example {n}");
  process.exit(1);
}}
const value = Number(raw);
if (value < 0) {{
  console.log("A factorial needs a number of 0 or more.");
  process.exit(1);
}}
if (value > 100) {{
  console.log("That number is too large; try 100 or less.");
  process.exit(1);
}}
let total = 1n;
for (let i = 2n; i <= BigInt(value); i++) {{
  total *= i;
}}
console.log(value + "! = " + total.toString());
'''
    return {"python": py, "c": c, "cpp": c.replace("#include <stdio.h>", '#include <cstdio>\n#include <iostream>'),
            "javascript": js}


def emit_fibonacci(ir):
    n = max(1, min(_int(ir.value("count", 10), 10), 50))
    py = f'''"""The first {n} Fibonacci numbers, from 0."""

COUNT = {n}

def sequence(count):
    a, b, out = 0, 1, []
    for _ in range(count):
        out.append(a)
        a, b = b, a + b
    return out


try:
    raw = input("How many terms? ").strip()
except EOFError:
    raw = ""
count = int(raw) if raw.lstrip("+").isdigit() else COUNT
if count < 1:
    print("Please choose at least one term.")
    raise SystemExit(1)
if count > 200:
    print("That is a lot of terms; choose 200 or fewer.")
    raise SystemExit(1)
terms = sequence(count)
print("Fibonacci: " + ", ".join(str(t) for t in terms))
print(f"Term {{count}} = {{terms[-1]}}")
'''
    c = f'''#include <stdio.h>

int main(void) {{
    long long a = 0, b = 1, next;
    int count, i;

    if (scanf("%d", &count) != 1) {{
        puts("Please enter how many terms you want, for example {n}");
        return 1;
    }}
    if (count < 1) {{
        puts("Please choose at least one term.");
        return 1;
    }}
    if (count > 92) {{
        puts("That many terms do not fit in long long; choose 92 or fewer.");
        return 1;
    }}
    printf("Fibonacci:");
    for (i = 0; i < count; i++) {{
        next = a;
        a = b;
        b = next + b;
        printf(" %lld", next);
    }}
    printf("\\nTerm %d = %lld\\n", count, a == 0 ? 0 : b - a);
    return 0;
}}
'''
    js = f'''// The first {n} Fibonacci numbers.
const fs = require("fs");

const raw = fs.readFileSync(0, "utf8").trim();
const count = /^\\d+$/.test(raw) ? Number(raw) : {n};
if (count < 1) {{
  console.log("Please choose at least one term.");
  process.exit(1);
}}
if (count > 1000) {{
  console.log("That is a lot of terms; choose 1000 or fewer.");
  process.exit(1);
}}
let a = 0n, b = 1n;
const terms = [];
for (let i = 0; i < count; i++) {{
  terms.push(a.toString());
  [a, b] = [b, a + b];
}}
console.log("Fibonacci: " + terms.join(", "));
console.log("Term " + count + " = " + terms[terms.length - 1]);
'''
    return {"python": py, "c": c, "cpp": c, "javascript": js}


def emit_primes(ir):
    limit = max(2, min(_int(ir.value("count", 50), 50), 100000))
    py = f'''"""Prime numbers up to {limit}, found with the sieve of Eratosthenes."""

LIMIT = {limit}

def sieve(top):
    if top < 2:
        return []
    keep = [True] * (top + 1)
    keep[0] = keep[1] = False
    for i in range(2, int(top ** 0.5) + 1):
        if keep[i]:
            for j in range(i * i, top + 1, i):
                keep[j] = False
    return [i for i, ok in enumerate(keep) if ok]


try:
    raw = input("Up to which number? ").strip()
except EOFError:
    raw = ""
top = int(raw) if raw.lstrip("+").isdigit() else LIMIT
if top < 2:
    print("There is no prime below 2.")
    raise SystemExit(0)
if top > 1_000_000:
    print("Please choose 1000000 or less.")
    raise SystemExit(1)
found = sieve(top)
print(f"Primes up to {{top}}: {{len(found)}}")
print("First few: " + ", ".join(str(p) for p in found[:20]))
'''
    c = f'''#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {{
    int top, i, j, count = 0;
    char *keep;

    if (scanf("%d", &top) != 1) {{
        puts("Please enter a number, for example {limit}");
        return 1;
    }}
    if (top < 2) {{
        puts("There is no prime below 2.");
        return 0;
    }}
    if (top > 1000000) {{
        puts("Please choose 1000000 or less.");
        return 1;
    }}
    keep = (char *) malloc((size_t)(top + 1));
    if (keep == NULL) {{
        puts("Not enough memory for that many numbers.");
        return 1;
    }}
    memset(keep, 1, (size_t)(top + 1));
    keep[0] = keep[1] = 0;
    for (i = 2; (long long)i * i <= top; i++) {{
        if (keep[i]) {{
            for (j = i * i; j <= top; j += i) {{
                keep[j] = 0;
            }}
        }}
    }}
    for (i = 2; i <= top; i++) {{
        if (keep[i]) {{
            count++;
        }}
    }}
    printf("Primes up to %d: %d\\n", top, count);
    printf("First few:");
    for (i = 2, j = 0; i <= top && j < 20; i++) {{
        if (keep[i]) {{
            printf(" %d", i);
            j++;
        }}
    }}
    printf("\\n");
    free(keep);
    return 0;
}}
'''
    js = f'''// Primes up to {limit}, with the sieve of Eratosthenes.
const fs = require("fs");

const raw = fs.readFileSync(0, "utf8").trim();
const top = /^\\d+$/.test(raw) ? Number(raw) : {limit};
if (top < 2) {{
  console.log("There is no prime below 2.");
  process.exit(0);
}}
if (top > 1000000) {{
  console.log("Please choose 1000000 or less.");
  process.exit(1);
}}
const keep = new Uint8Array(top + 1).fill(1);
keep[0] = keep[1] = 0;
for (let i = 2; i * i <= top; i++) {{
  if (keep[i]) {{
    for (let j = i * i; j <= top; j += i) keep[j] = 0;
  }}
}}
const found = [];
for (let i = 2; i <= top; i++) {{
  if (keep[i]) found.push(i);
}}
console.log("Primes up to " + top + ": " + found.length);
console.log("First few: " + found.slice(0, 20).join(", "));
'''
    return {"python": py, "c": c, "cpp": c, "javascript": js}


def emit_statistics(ir):
    n, top, dp = count_of(ir), max_value(ir), precision(ir)
    fmt = f"%.{dp}f"
    py = f'''"""Total, smallest, largest and average of {n} numbers."""

COUNT = {n}

def read_numbers(count):
    values = []
    for _ in range(count):
        try:
            raw = input()
        except EOFError:
            break
        try:
            value = float(raw)
        except ValueError:
            print("Please enter a number, for example 42")
            raise SystemExit(1)
        if abs(value) > {top * 100}:
            print("That number is too large for this program.")
            raise SystemExit(1)
        values.append(value)
    return values


values = read_numbers(COUNT)
if not values:
    print("No numbers were given.")
    raise SystemExit(1)

total = sum(values)
average = total / len(values)
print(f"Count     : {{len(values)}}")
print(f"Total     : {{total:.{dp}f}}")
print(f"Smallest  : {{min(values):.{dp}f}}")
print(f"Largest   : {{max(values):.{dp}f}}")
print(f"Average   : {{average:.{dp}f}}")
'''
    c = f'''#include <stdio.h>

#define COUNT {n}
#define PLACES {dp}

int main(void) {{
    double value, total = 0, smallest = 0, largest = 0;
    int i, n = 0;

    for (i = 0; i < COUNT; i++) {{
        if (scanf("%lf", &value) != 1) {{
            puts("Please enter a number, for example 42");
            return 1;
        }}
        if (n == 0 || value < smallest) smallest = value;
        if (n == 0 || value > largest) largest = value;
        total += value;
        n++;
    }}
    if (n == 0) {{
        puts("No numbers were given.");
        return 1;
    }}
    printf("Count     : %d\\n", n);
    printf("Total     : {fmt}\\n", total);
    printf("Smallest  : {fmt}\\n", smallest);
    printf("Largest   : {fmt}\\n", largest);
    printf("Average   : {fmt}\\n", total / n);
    return 0;
}}
'''
    js = f'''// Count, total, smallest, largest and average.
const fs = require("fs");

const COUNT = {n};
const tokens = fs.readFileSync(0, "utf8").trim().split(/\\s+/).filter(Boolean);
if (!tokens.length) {{
  console.log("No numbers were given.");
  process.exit(1);
}}
const values = tokens.slice(0, COUNT).map(Number);
if (values.some(Number.isNaN)) {{
  console.log("Please enter a number, for example 42");
  process.exit(1);
}}
const total = values.reduce((a, b) => a + b, 0);
console.log("Count     : " + values.length);
console.log("Total     : " + total.toFixed({dp}));
console.log("Smallest  : " + Math.min(...values).toFixed({dp}));
console.log("Largest   : " + Math.max(...values).toFixed({dp}));
console.log("Average   : " + (total / values.length).toFixed({dp}));
'''
    return {"python": py, "c": c, "cpp": c, "javascript": js}


def property_of(ir):
    low = (ir.goal or "") + " " + (ir.raw or "")
    low = low.lower()
    for name in ("palindrome", "armstrong", "perfect", "prime", "divisible", "even"):
        if name in low:
            return "even_odd" if name in ("even", "divisible") else name
    return "even_odd"


def emit_number_checks(ir):
    prop = property_of(ir)
    if prop == "palindrome":
        py = '''"""Is the text a palindrome? Letters and digits only, ignoring case."""


def clean(text):
    return "".join(c.lower() for c in text if c.isalnum())


def is_palindrome(text):
    body = clean(text)
    return bool(body) and body == body[::-1]


try:
    line = input("Type a word or a sentence: ")
except EOFError:
    line = ""
if not clean(line):
    print("Please type something first.")
    raise SystemExit(1)
answer = "" if is_palindrome(line) else " NOT"
print('"' + line.strip() + '" is' + answer + " a palindrome.")
'''
        return {"python": py}
    if prop != "even_odd":
        return {}
    py = '''"""Is a whole number even or odd?"""

try:
    raw = input("Enter a whole number: ").strip()
except EOFError:
    raw = ""
if not raw.lstrip("-").isdigit():
    print("Please enter a whole number, for example 7")
    raise SystemExit(1)
value = int(raw)
print(f"{value} is {'even' if value % 2 == 0 else 'odd'}.")
'''
    c = '''#include <stdio.h>

int main(void) {
    long long value;

    if (scanf("%lld", &value) != 1) {
        puts("Please enter a whole number, for example 7");
        return 1;
    }
    if (value == 0) {
        puts("0 is even.");
        return 0;
    }
    printf("%lld is %s.\\n", value, value % 2 == 0 ? "even" : "odd");
    return 0;
}
'''
    js = '''// Is the number even or odd?
const fs = require("fs");

const raw = fs.readFileSync(0, "utf8").trim();
if (!/^-?\\d+$/.test(raw)) {
  console.log("Please enter a whole number, for example 7");
  process.exit(1);
}
const value = Number(raw);
console.log(value + " is " + (value % 2 === 0 ? "even" : "odd") + ".");
'''
    return {"python": py, "c": c, "cpp": c.replace("#include <stdio.h>", '#include <cstdio>\n#include <iostream>'),
            "javascript": js}


def emit_search_sort(ir):
    n = count_of(ir)
    py = f'''"""Sort {n} numbers, then find one with a binary search."""

def bubble(values):
    items = list(values)
    for i in range(len(items)):
        for j in range(len(items) - 1 - i):
            if items[j] > items[j + 1]:
                items[j], items[j + 1] = items[j + 1], items[j]
    return items


def binary_search(items, want):
    low, high = 0, len(items) - 1
    while low <= high:
        middle = (low + high) // 2
        if items[middle] == want:
            return middle
        if items[middle] < want:
            low = middle + 1
        else:
            high = middle - 1
    return -1


try:
    raw = input()
    want = input()
except EOFError:
    raw, want = "", ""
try:
    values = [float(x) for x in raw.split()]
    target = float(want)
except ValueError:
    print("Numbers only, please.")
    raise SystemExit(1)
if not values:
    print("Please type " + str({n}) + " numbers first.")
    raise SystemExit(1)
items = bubble(values)
print("Sorted  : " + " ".join(f"{{v:g}}" for v in items))
where = binary_search(items, target)
print(f"{{target:g}} is at position {{where + 1}}" if where >= 0 else f"{{target:g}} is not in the list.")
'''
    js = '''// Sort numbers, then find one with a binary search.
const fs = require("fs");

const lines = fs.readFileSync(0, "utf8").trim().split(/\\n/);
const values = (lines[0] || "").split(/\\s+/).filter(Boolean).map(Number);
if (!values.length || values.some(Number.isNaN)) {
  console.log("Numbers only, please.");
  process.exit(1);
}
const target = Number(lines[1] || "NaN");
const items = values.slice().sort((a, b) => a - b);
let low = 0, high = items.length - 1, where = -1;
while (low <= high) {
  const middle = Math.floor((low + high) / 2);
  if (items[middle] === target) { where = middle; break; }
  if (items[middle] < target) low = middle + 1; else high = middle - 1;
}
console.log("Sorted  : " + items.join(" "));
console.log(where >= 0 ? target + " is at position " + (where + 1) : target + " is not in the list.");
'''
    return {"python": py, "javascript": js}


def emit_number_base(ir):
    py = '''"""Decimal to binary, octal and hexadecimal, and back again."""

def to_base(value, base):
    if value == 0:
        return "0"
    digits, sign = "", "-" if value < 0 else ""
    value = abs(value)
    while value:
        digits = "0123456789abcdef"[value % base] + digits
        value //= base
    return sign + digits


def from_base(text, base):
    return int(text, base)


try:
    raw = input("Enter a decimal number: ").strip()
except EOFError:
    raw = ""
if not raw.lstrip("-").isdigit():
    print("Please enter a whole number, for example 10")
    raise SystemExit(1)
value = int(raw)
print(f"{value} in binary    : {to_base(value, 2)}")
print(f"{value} in octal      : {to_base(value, 8)}")
print(f"{value} in hexadecimal: {to_base(value, 16)}")
'''
    c = '''#include <stdio.h>

static void print_binary(long long value) {
    char digits[65];
    int i = 0;
    if (value == 0) {
        putchar('0');
        return;
    }
    if (value < 0) {
        putchar('-');
        value = -value;
    }
    while (value > 0) {
        digits[i++] = (char)('0' + (value % 2));
        value /= 2;
    }
    while (i > 0) {
        putchar(digits[--i]);
    }
}

int main(void) {
    long long value;

    if (scanf("%lld", &value) != 1) {
        puts("Please enter a whole number, for example 10");
        return 1;
    }
    printf("%lld in binary    : ", value);
    print_binary(value);
    printf("\\n");
    printf("%lld in octal      : %llo\\n", value);
    printf("%lld in hexadecimal: %llx\\n", value);
    return 0;
}
'''
    return {"python": py, "c": c, "cpp": c}


def emit_unit_converter(ir):
    py = '''"""Kilometres to miles, using the exact factor."""

FACTOR = 0.621371


def km_to_miles(km):
    return km * FACTOR


try:
    raw = input("How many kilometres? ").strip()
except EOFError:
    raw = ""
if not raw or raw.lower() == "nan":
    print("Please enter a distance, for example 5")
    raise SystemExit(1)
try:
    km = float(raw)
except ValueError:
    print("Please enter a distance, for example 5")
    raise SystemExit(1)
if km < 0:
    print("A distance cannot be negative.")
    raise SystemExit(1)
print(f"{km:g} km = {km_to_miles(km):.2f} miles")
'''
    return {"python": py}


def emit_string_tools(ir):
    py = '''"""Count words, characters and vowels in a line of text."""

try:
    line = input("Type some text: ")
except EOFError:
    line = ""
if not line.strip():
    print("Please type something first.")
    raise SystemExit(1)
words = line.split()
vowels = sum(1 for c in line.lower() if c in "aeiou")
print("Words    : " + str(len(words)))
print("Letters  : " + str(sum(1 for c in line if c.isalpha())))
print("Vowels   : " + str(vowels))
print("Reversed : " + line[::-1].strip())
'''
    return {"python": py}


def emit_file_records(ir):
    name = str(ir.value("file_name", "marks.txt"))
    py = f'''"""Write {count_of(ir)} student marks to a file, then read them back."""

FILE = "{name}"


def save(records):
    with open(FILE, "w", encoding="utf-8") as handle:
        for name, mark in records:
            handle.write("{{}},{{}}\\n".format(name, mark))


def load():
    records = []
    try:
        with open(FILE, encoding="utf-8") as handle:
            for line in handle:
                parts = line.strip().split(",")
                if len(parts) == 2:
                    try:
                        records.append((parts[0], float(parts[1])))
                    except ValueError:
                        print("Skipping a line that is not a mark: " + line.strip())
    except FileNotFoundError:
        return []
    return records


rows = [("Aline", 72), ("Eric", 48), ("Divine", 91), ("Jean", 60), ("Chantal", 35)][: {count_of(ir)}]
save(rows)
back = load()
print("Saved " + str(len(back)) + " records to " + FILE)
if back:
    average = sum(m for _, m in back) / len(back)
    print("Average mark in the file: {{:.2f}}".format(average))
    print("Who passed (>= 50): " + ", ".join(n for n, m in back if m >= 50))
else:
    print("The file held nothing.")
'''
    return {"python": py}


def emit_oop_class(ir):
    py = '''"""A Student class: it holds the marks and answers questions about them."""


class Student:
    """One student with a name and a list of marks."""

    def __init__(self, name, marks=None, pass_mark=50):
        if not name:
            raise ValueError("a student needs a name")
        self.name = name
        self.marks = list(marks or [])
        self.pass_mark = pass_mark

    def add(self, mark):
        if not 0 <= mark <= 100:
            raise ValueError("a mark must be between 0 and 100")
        self.marks.append(mark)
        return self

    def average(self):
        return sum(self.marks) / len(self.marks) if self.marks else 0.0

    def passed(self):
        return self.average() >= self.pass_mark

    def __str__(self):
        return f"{self.name}: average {self.average():.2f}, {'passed' if self.passed() else 'failed'}"


people = [Student("Aline", [70, 80, 90]), Student("Eric", [30, 40, 45])]
for person in people:
    print(person)

best = max(people, key=lambda p: p.average())
print("Best average: " + str(best))
'''
    return {"python": py}


def emit_database_crud(ir):
    table = str(ir.value("table_name", "students"))
    sql = f'''-- Students table: create it, fill it, then ask the question.
CREATE TABLE {table} (
    id    INTEGER PRIMARY KEY,
    name  TEXT NOT NULL,
    mark  INTEGER NOT NULL CHECK (mark BETWEEN 0 AND 100)
);

INSERT INTO {table} (id, name, mark) VALUES
    (1, 'Aline', 72),
    (2, 'Eric', 48),
    (3, 'Divine', 91),
    (4, 'Jean', 60),
    (5, 'Chantal', 35);

SELECT AVG(mark) AS class_average FROM {table};

SELECT name, mark FROM {table} WHERE mark >= 50 ORDER BY mark DESC;
'''
    return {"sql": sql}


FAMILY_EMITTERS = {
    "marks_analysis": lambda ir: emit_average(ir, analysis=True),
    "average": lambda ir: emit_average(ir, analysis=False),
    "statistics": emit_statistics,
    "factorial": emit_factorial,
    "fibonacci": emit_fibonacci,
    "primes": emit_primes,
    "number_checks": emit_number_checks,
    "search_sort": emit_search_sort,
    "number_base": emit_number_base,
    "unit_converter": emit_unit_converter,
    "string_tools": emit_string_tools,
    "oop_class": emit_oop_class,
    "file_records": emit_file_records,
    "database_crud": emit_database_crud,
}

EMITTERS = {"families": FAMILY_EMITTERS, "languages": ("python", "c", "cpp", "javascript", "sql")}


def build(ir):
    """(source, code) for the IR's language, or (why_not, None)."""
    emit = FAMILY_EMITTERS.get(ir.family)
    if emit is None:
        return "no recipe writes this family yet", None
    made = emit(ir) or {}
    if ir.language not in made:
        return f"this recipe writes {', '.join(sorted(made))} but not {ir.language}", None
    return None, made[ir.language]
