"""Cpp adapter."""
from pie.builtin.languages.base import LanguageAdapter


class CppAdapter(LanguageAdapter):
    name, key, extension, runner = "C++", "cpp", ".cpp", "cpp"
    topics = ("classes", "inheritance", "templates", "stl", "exceptions", "files")

