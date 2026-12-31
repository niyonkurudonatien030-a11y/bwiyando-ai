"""Css adapter."""
from pie.builtin.languages.base import LanguageAdapter


class CssAdapter(LanguageAdapter):
    name, key, extension, runner = "CSS", "css", ".css", ""
    topics = ("box-model", "layout", "responsive", "animation")

