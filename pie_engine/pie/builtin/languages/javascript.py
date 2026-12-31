"""JavaScript adapter."""
from pie.builtin.languages.base import LanguageAdapter


class JavaScriptAdapter(LanguageAdapter):
    name, key, extension, runner = "JavaScript", "javascript", ".js", "javascript"
    topics = ("arrays", "classes", "async", "forms", "dom", "http")

