"""Turns a sentence into an IR. Language, intent and family come from words, not from a model."""
import re

from pie.apec.ir.schema import LANGUAGES, TaskIR, slug
from pie.apec.understanding import ambiguity_detector, requirement_extractor as rq

try:                                    # the built-in PIE word tables, when APEC sits inside pie_engine
    from pie.builtin import natural
except ImportError:                     # standalone use (tests, another machine)
    natural = None

# Order matters: a specific shape wins over a general one. These rules were corrected against
# training/apec_data/apec_family_labels.jsonl.gz, which labels PIE's own 264 verified examples.
FAMILY_RULES = (
    ("marks_analysis", r"(?<!without )\b(average|mean|mark|marks|note|notes)\b[^.]{0,90}\b(pass|passes|passed|passing|failing|failed|fails|grade)\b"
                       r"|\b(pass|passes|passed|passing|failed|fails)\b[^.]{0,90}\b(average|mean|marks|students)\b"),
    ("database_crud", r"\b(sql|sqlite|postgres|primary key|foreign key|group by)\b"
                      r"|\b(table|tables)\b[^.]{0,60}\b(insert|select|create|join|query|rows?|records?|values?)\b"
                      r"|\b(insert|select|join|update|delete)\b[^.]{0,40}\b(into|from|table|rows?|values?|join)\b"),
    ("web_page", r"\b(website|web site|web page|landing page|page for|portfolio|form page|login page|homepage|home page|urubuga|accueil)\b"),
    ("file_records", r"\b(file|csv|txt|disk)\b[^.]{0,70}\b(save|store|read|write|records?|contact|student|marks|data|list)\b"
                     r"|\b(records?|contacts|student data)\b[^.]{0,70}\b(file|csv|save|store|read|write)\b"),
    ("oop_class", r"\b(classes|object|objects|encapsul|constructor|method|methods|attribute|struct|structures)\b"
                  r"|\bclass\b(?![^.]{0,24}\b(average|mean|mark|marks|mass)\b)"),
    ("matrix", r"\b(matrix|matrices|2\s*d array|two dimensional array|transpose|determinant)\b"),
    ("search_sort", r"\b(binary search|linear search|bubble sort|selection sort|insertion sort|sorting|sorted|to sort)\b|\bsort\b"),
    ("number_base", r"\b(binaire|octal|hexadecimal|hex|base conversion|number base|base 2|base 16)\b|\bbinary\b(?![^.]{0,14}\bsearch\b)"),
    ("factorial", r"\b(factorial|factorielle|faktoriye)\b"),
    ("fibonacci", r"\bfibonacci|fib(onacci)? (series|sequence|number)|first \d+ fib"),
    ("primes", r"\b(prime|primes|premier|premiers|umwimerere)\b"),
    ("unit_converter", r"\b(convert|conversion|converter|hindura)\b[^.]{0,50}"
                       r"\b(km|kilometre|kilometres|kilometer|kilometers|mile|miles|metre|metres|meter|feet|foot|"
                       r"celsius|fahrenheit|kelvin|kg|kilo|gram|pound|pounds|litre|liters|liter|inch|inches)\b"
                       r"|\b(temperature|currency|unit)\b[^.]{0,30}\b(convert|converter|change)\b"),
    ("calculator", r"\b(calculator|calculatrice|arithmetic operations?|calculate two)\b"),
    ("string_tools", r"\bstring\b|\b(words?|vowels?|consonants?|characters?|letters?)\b[^.]{0,50}\b(count|reverse|uppercase|lowercase)\b"
                     r"|\b(count|reverse)\b[^.]{0,30}\b(words?|characters?|letters?|text|string|sentence)\b"),
    ("number_checks", r"\b(even|odd|pair|impair|palindrome|perfect number|armstrong|divisible|largest of|smallest of|greatest of)\b"),
    ("statistics", r"\b(statistics|standard deviation|median)\b"
                   r"|^(?=.*\b(sum|total|igiteranyo)\b)(?=.*\b(minimum|maximum|smallest|largest|highest|lowest|mean|average)\b)"),
    ("average", r"\b(average|mean|impuzandengo|moyenne)\b"),
)

OUTPUTS = {
    "marks_analysis": ["class_average", "passed_students", "failed_students"],
    "average": ["average"],
    "statistics": ["sum", "minimum", "maximum", "average"],
    "factorial": ["factorial"],
    "fibonacci": ["sequence"],
    "primes": ["primes"],
    "number_checks": ["result", "message"],
    "search_sort": ["found_position", "sorted_values"],
    "string_tools": ["processed_text", "count"],
    "matrix": ["matrix_result"],
    "number_base": ["converted_value"],
    "file_records": ["records_read", "records_written"],
    "oop_class": ["object_state", "method_results"],
    "database_crud": ["created_table", "selected_rows"],
    "calculator": ["result"],
    "unit_converter": ["converted_value"],
    "web_page": ["page_files"],
    "general": ["output"],
}


# APEC's own programming words in the languages Bwiyando answers in. pie.builtin.natural has the
# general dictionary; these are the terms a programming request needs, so a Kinyarwanda request reaches
# the same rules as the English one. Add here (never silently) when the labels say a word is missed.
DOMAIN_WORDS = {
    "rw": {"impuzandengo": "average", "amanota": "marks", "inota": "mark", "abanyeshuri": "students",
           "abatsinze": "passed", "batsinze": "passed", "gutsinda": "pass", "abaneshejwe": "failed",
           "baneshejwe": "failed", "gucika": "fail", "ure": "you",
           "umwimerere": "prime", "faktoriye": "factorial", "itondeka": "sort", "tondeka": "sort",
           "gutondeka": "sort", "gushakisha": "search", "shakisha": "search", "kubara": "calculate",
           "ibara": "calculate", "igiteranyo": "sum", "muto": "smallest", "munini": "largest",
           "idosiye": "file", "imibare": "numbers", "umubare": "number", "urutonde": "list",
           "klaso": "class", "ishuri": "school", "gucika": "fail", "gutsinda": "pass", "kinyarwanda": "",
           "porogaramu": "program", "andika": "write", "kora": "create", "andikamo": "write"},
    "fr": {"moyenne": "average", "notes": "marks", "note": "mark", "eleve": "student", "eleves": "students",
           "premier": "prime", "factorielle": "factorial", "trier": "sort", "tri": "sort", "structure": "class",
           "recherche": "search", "fichier": "file", "tableau": "array", "classe": "class", "objet": "object",
           "convertir": "convert", "conversion": "convert", "binaire": "binary", "pair": "even", "impair": "odd",
           "palindrome": "palindrome", "somme": "sum", "total": "sum", "minimum": "smallest", "maximum": "largest",
           "page": "web page", "site": "website", "ecris": "write", "cree": "create", "programme": "program"},
    "sw": {"wastani": "average", "alama": "marks", "wanafunzi": "students", "namba": "numbers", "msongamko": "sort",
           "tafuta": "search", "faili": "file", "andika": "write", "tengeneza": "create", "jumla": "sum"},
}


def domain_english(text, locale=None):
    """Kinyarwanda / French / Swahili programming words into the English words the rules use.
    With no locale (or when PIE read the sentence as English) every table is tried: a student writing
    'klaso' means 'class' whichever detector fired."""
    table = {}
    for key in ([locale, "en"] if locale else list(DOMAIN_WORDS) + ["en"]):
        table.update(DOMAIN_WORDS.get(key, {}))
    return re.sub(r"[A-Za-zàâäéèêëîïôöùûç'\-]+", lambda m: table.get(m.group().lower(), m.group()), (text or "").lower())


def family_of(text):
    low = (text or "").lower()
    for family, pattern in FAMILY_RULES:
        if re.search(pattern, low, re.I):
            return family
    return "general"


def title_of(text, family, entities):
    m = re.search(r"\b(a|an|the|pour|a simple|write a|create a)\s+([a-z][a-z0-9 -]{3,46})", text or "", re.I)
    words = (m.group(2) if m else family.replace("_", " ")).strip(" .,")
    return (entities.get("title") or words)[:60].capitalize()


def code_hints(code):
    """Words the program itself shows: headers, keywords, calls. A request that only says 'fix this'
    still gets a language, and sometimes a family, from the code."""
    if not (code or "").strip():
        return ""
    low = code.lower()
    found = []
    for needle, word in (("#include <stdio", "numbers"), ("scanf", "input"), ("printf", "print"),
                         (" def ", "function"), ("class ", "class"), ("select ", "sql"), ("insert ", "sql"),
                         ("create table", "table"), ("fopen", "file"), ("open(", "file"), ("matrix", "matrix"),
                         ("factorial", "factorial"), ("fib", "fibonacci"), ("prime", "prime"),
                         ("sort", "sort"), ("search", "search"), ("average", "average"), ("strlen", "string")):
        if needle in low:
            found.append(word)
    return " ".join(found)


def parse(prompt, code="", language=None, locale=None):
    """The understanding engine's whole job in one call."""
    prompt = (prompt or "").strip()
    loc = locale or (natural.locale_of(prompt) if natural else "en")
    english = natural.to_english(prompt, loc) if (natural and loc != "en") else prompt
    text = domain_english(english, loc if loc != "en" else None)
    body = (text + " " + code_hints(code)).strip()
    given = {"c++": "cpp", "js": "javascript", "py": "python"}.get(str(language).lower(), str(language).lower()) if language else None
    lang = (natural.language_of(prompt, code, given) if natural else None) or given
    if lang not in LANGUAGES and natural:
        lang = natural.language_of(prompt, code)
    if lang not in LANGUAGES:
        lang = "python"
    facts = rq.extract(body)
    family = family_of(body)
    if family == "general" and lang in ("html", "css"):
        family = "web_page"
    constraints = {k: v for k, v in facts["quantities"].items()}
    if family == "web_page":
        lang = "html"
    ir = TaskIR(
        family=family,
        language=lang,
        title=title_of(body, family, facts["entities"]),
        goal=body[:560],
        inputs={"source": facts["input_source"], "kind": _input_kind(family, body),
                **({"names": facts["entities"]["title"]} if facts["entities"].get("title") else {})},
        constraints=constraints,
        outputs=list(OUTPUTS.get(family, ["output"])),
        features=rq.features(body) + (["user_input"] if facts["input_source"] == "stdin" else []),
        locale=loc,
        key=slug(f"{family}-{lang}"),
        raw=prompt,
    )
    ir.constraints["output_target"] = rq.output_target(body)
    if code.strip():
        ir.features.append("review")
    ambiguity_detector.detect(ir)
    return ir


def _input_kind(family, text):
    low = (text or "").lower()
    if family in ("marks_analysis", "average", "statistics", "search_sort", "file_records"):
        return "numbers" if "mark" not in low else "marks"
    if family == "string_tools":
        return "text"
    if family in ("matrix",):
        return "grid"
    return "number"
