"""Sql adapter."""
from pie.builtin.languages.base import LanguageAdapter


class SqlAdapter(LanguageAdapter):
    name, key, extension, runner = "SQL", "sql", ".sql", ""
    topics = ("schema", "crud", "joins", "views")

