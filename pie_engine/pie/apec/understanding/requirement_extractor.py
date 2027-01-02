"""Pulls the requirements out of the sentence: numbers, names, features, where data comes from."""
import re

NUMBER_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
                "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "twenty": 20, "fifty": 50,
                "hundred": 100, "cinci": 5, "ziri": 5}

FEATURE_CUES = (
    ("function", r"\b(function|method|procedure|def\b|sub\-programm|" + "|".join((r"fonction", r"fonksyon")) + r")\b"),
    ("loop", r"\b(loop|iterate|for each|repeats?|boucle|inshuro|kora inshuro)\b"),
    ("class", r"\b(class|object|objets?|structure de donnees)\b"),
    ("file_output", r"\b(file|save|write to|export|disk|fichier|dosife|ububiko bw'idosiye)\b"),
    ("menu", r"\b(menu|options?|choice|list of operations)\b"),
    ("error_handling", r"\b(invalid|error|validate|check input|guard|handle)\b"),
    ("tests", r"\b(unit test|tests?\b|pytest|test case)\b"),
    ("recursion", r"\b(recursive|recursion|self.?call|recall (it)?self)\b"),
    ("user_input", r"\b(ask|input|prompt|read from (the )?keyboard|enter|type)\b"),
    ("join", r"\b(join|two tables|inner join|left join|relate)\b"),
    ("aggregate", r"\b(count|sum|average|total|max|min|group by)\b"),
)


def number(text):
    """The first written or spelled number, or None."""
    m = re.search(r"\b(\d{1,4})\b", text)
    if m:
        return int(m.group(1))
    for word in re.findall(r"[a-z]+", text.lower()):
        if word in NUMBER_WORDS:
            return NUMBER_WORDS[word]
    return None


def quantities(text):
    """The numbers a program needs, and which of them were never given."""
    low = text.lower()
    out = {}
    m = re.search(r"\b(?:first|only|top)\s+(\d{1,4})\b", low) or re.search(r"(\d{1,4})\s+(?:students|marks|numbers|items|rows|values|records|entries|names)", low)
    if m:
        out["count"] = int(m.group(1))
    else:
        plain = re.search(r"\b(?:of|for|the)\s+(?:first\s+)?(\d{1,4})\b", low)
        if plain:
            out["count"] = int(plain.group(1))
    if "count" not in out:
        for word in re.findall(r"[a-z]+", low):
            if word in NUMBER_WORDS and NUMBER_WORDS[word] > 1:
                out["count"] = NUMBER_WORDS[word]
                break
    pm = re.search(r"pass(?:\s*(?:mark|score|grade))?[^0-9a-z]{0,12}(\d{1,3})\s*%?", low)
    if pm:
        out["pass_mark"] = int(pm.group(1))
    top = re.search(r"(?:out of|maximum|max|scale of)\s*(?:a\s*)?(\d{1,3})", low)
    if top:
        out["max_value"] = int(top.group(1))
    if "max_value" not in out and re.search(r"\bmarks?\b", low) and re.search(r"\b(0|100)\s*to\s*(100|1000)\b", low):
        out["max_value"] = int(re.search(r"\b(0|100)\s*to\s*(100|1000)\b", low).group(2))
    return out


def entities(text):
    """Names the person gave for files, tables, variables or the page title."""
    out = {}
    for field, pattern in (("file", r'["\']?([\w./-]+\.(?:csv|txt|json|db|sqlite3?|dat))["\']?'),
                           ("table", r"\btable\s+[\"']?([a-z_][a-z0-9_]{1,30})"),
                           ("title", r'(?:called|named|titled|for a)\s+["\']([^"\']{2,60})["\']'),
                           ("subject", r"\b(?:about|for)\s+([a-z][a-z0-9 -]{2,40})$")):
        m = re.search(pattern, text, re.I)
        if m:
            out[field] = m.group(1).strip()
    return out


def features(text):
    """Extra capabilities the sentence asks for, used by the planner and the test engine."""
    low = text.lower()
    return [name for name, pattern in FEATURE_CUES if (re.search(pattern, low) if pattern else (name in low))]


def input_source(text):
    """Where the program's data comes from."""
    low = text.lower()
    if re.search(r"\b(file|csv|txt|load from|read from a file)\b", low):
        return "file"
    if re.search(r"\b(hardcoded|given|list is|already|assume the (values|marks)|example data)\b", low):
        return "literal"
    if re.search(r"\b(enter|input|type|ask|prompt|keyboard)\b", low):
        return "stdin"
    return "stdin" if re.search(r"\b(marks|numbers|values|data)\b", low) else "literal"


def output_target(text):
    low = text.lower()
    if re.search(r"\b(print|show|display|output to (the )?(screen|console)|stdout)\b", low):
        return "stdout"
    if re.search(r"\b(save|write|store|export)\b.*\b(file|csv|txt|disk)\b", low):
        return "file"
    return "stdout"


def extract(text):
    """Everything the extractor knows, as one dict."""
    return {"quantities": quantities(text), "entities": entities(text), "features": features(text),
            "input_source": input_source(text), "output_target": output_target(text)}
