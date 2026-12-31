"""Which programming language, which task, which human language. Word lists, not AI."""
import re
import unicodedata

LANGUAGES = ("c", "cpp", "python", "javascript", "html", "css", "sql")
NAMES = {"c": "C", "cpp": "C++", "python": "Python", "javascript": "JavaScript", "html": "HTML", "css": "CSS", "sql": "SQL"}


def plain(text):
    """Lower case, without accents."""
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


# request words in Kinyarwanda, French and Swahili -> the English word the engine understands
WORDS = {
    "rw": {"andika": "write", "kora": "create", "sobanura": "explain", "kosora": "fix", "ikosa": "error", "amakosa": "error",
           "hindura": "convert", "impuzandengo": "average", "amanota": "marks", "abanyeshuri": "student", "umunyeshuri": "student",
           "urubuga": "website", "porogaramu": "program", "imibare": "numbers", "guteranya": "add", "inshuro": "loop",
           "ububiko": "database", "umubare": "number", "urutonde": "list", "umwirondoro": "portfolio", "iyandikishe": "register"},
    "fr": {"ecris": "write", "ecrire": "write", "cree": "create", "creer": "create", "explique": "explain", "expliquer": "explain",
           "corrige": "fix", "erreur": "error", "convertis": "convert", "moyenne": "average", "notes": "marks", "etudiant": "student",
           "etudiants": "student", "site": "website", "programme": "program", "calculatrice": "calculator", "boucle": "loop",
           "donnees": "database", "formulaire": "form", "liste": "list", "fonction": "functions", "pointeur": "pointers"},
    "sw": {"andika": "write", "tengeneza": "create", "eleza": "explain", "rekebisha": "fix", "kosa": "error", "badilisha": "convert",
           "wastani": "average", "alama": "marks", "wanafunzi": "student", "mwanafunzi": "student", "tovuti": "website",
           "programu": "program", "kikokotoo": "calculator", "kitanzi": "loop", "hifadhidata": "database", "fomu": "form",
           "orodha": "list"},
}
_MARKERS = {
    "rw": {"ndashaka", "porogaramu", "sobanura", "kosora", "mu", "kinyarwanda", "amanota", "abanyeshuri", "urubuga", "ya", "yo"},
    "fr": {"ecris", "cree", "explique", "corrige", "une", "des", "moi", "le", "les", "programme", "francais"},
    "sw": {"tengeneza", "eleza", "rekebisha", "ya", "kwa", "tovuti", "wastani", "kiswahili", "programu", "nataka"},
}
INTRO = {
    "en": "Here is a solution from PIE's built-in library.",
    "rw": "Dore igisubizo kivuye mu bubiko bwa PIE. Ibisobanuro birambuye biri mu Cyongereza.",
    "fr": "Voici une solution tirée de la bibliothèque de PIE. Les explications détaillées sont en anglais.",
    "sw": "Hili hapa suluhisho kutoka maktaba ya PIE. Maelezo ya kina ni kwa Kiingereza.",
}


def locale_of(text, given=None):
    if given in INTRO and given != "en":
        return given
    words = set(re.findall(r"[a-z]+", plain(text)))
    best = max(_MARKERS, key=lambda k: len(words & _MARKERS[k]))
    return best if len(words & _MARKERS[best]) >= 2 else "en"


def to_english(text, locale):
    table = WORDS.get(locale, {})
    return re.sub(r"[a-z]+", lambda m: table.get(m.group(), m.group()), plain(text))


def language_of(text, code="", given=None):
    """The requested language, or None when the person did not say."""
    if given:
        g = {"c++": "cpp", "js": "javascript", "py": "python"}.get(given.lower(), given.lower())
        if g in LANGUAGES:
            return g
    low = plain(text)
    for pattern, language in ((r"c\+\+|\bcpp\b", "cpp"), (r"\bjavascript\b|\bnode(\.js)?\b|\bjs\b", "javascript"),
                              (r"\bpython\b", "python"), (r"\bsql\b|\bsqlite\b|\bpostgres", "sql"),
                              (r"\bhtml\b", "html"), (r"\bcss\b|\bflexbox\b", "css"),
                              (r"\b(in|a|en) c\b|\bc (program|language|function|code)|\bprogramme c\b|\blanguage c\b|\blangage c\b|\bya c\b", "c")):
        if re.search(pattern, low):
            return language
    if code.strip():
        return guess(code)
    return None


def guess(code):
    if re.search(r"^\s*#\s*include", code, re.M):
        return "cpp" if re.search(r"std::|cout|cin|<iostream>|\bclass\b|<vector>|<string>", code) else "c"
    if re.search(r"<(!doctype|html|body|div|head|p|form)\b", code, re.I):
        return "html"
    if re.search(r"^\s*(select|insert|update|delete|create)\b[\s\S]*(\bfrom\b|\binto\b|\btable\b|\bset\b)", code, re.I):
        return "sql"
    if re.search(r"console\.|\bfunction\b|=>|\b(const|let)\s+\w+\s*=|document\.", code):
        return "javascript"
    if re.search(r"^\s*(def|class|import|from)\s|\bprint\(|:\s*$", code, re.M):
        return "python"
    if re.search(r"[.#]?[\w-]+\s*\{[^{}]*:[^{}]*\}", code):
        return "css"
    if re.search(r"\bint\s+\w+\s*\(|\bprintf\s*\(", code):
        return "c"
    return None


def intent_of(text, code=""):
    low = plain(text)
    for intent, pattern in (("convert", r"\b(convert|translate|port|rewrite)\b"),
                            ("debug", r"\b(debug|fix|find (an |the )?errors?|error|bug|not working|wrong|fails?|crash)\b"),
                            ("explain", r"\b(explain|what does|how does|what is|understand)\b"),
                            ("test", r"\b(tests?|unit test)\b"),
                            ("generate", r"\b(write|create|build|make|generate|design|implement|calculate|show|give|example)\b")):
        if re.search(pattern, low):
            return intent
    return "debug" if code.strip() else "generate"
