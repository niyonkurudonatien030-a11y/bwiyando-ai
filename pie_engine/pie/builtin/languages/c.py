"""C adapter."""
from pie.builtin.languages.base import LanguageAdapter


class CAdapter(LanguageAdapter):
    name, key, extension, runner = "C", "c", ".c", "c"
    topics = ("variables", "loops", "functions", "arrays", "strings", "pointers", "structures", "files", "memory", "data-structures")

