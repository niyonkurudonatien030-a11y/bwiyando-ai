"""Html adapter."""
from pie.builtin.languages.base import LanguageAdapter


class HtmlAdapter(LanguageAdapter):
    name, key, extension, runner = "HTML", "html", ".html", ""
    topics = ("structure", "forms", "tables")

