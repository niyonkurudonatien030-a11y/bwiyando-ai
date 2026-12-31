"""One adapter per supported language. Add a language by adding a module and one line here."""
from .c import CAdapter
from .cpp import CppAdapter
from .css import CssAdapter
from .html import HtmlAdapter
from .javascript import JavaScriptAdapter
from .python import PythonAdapter
from .sql import SqlAdapter

ADAPTERS = {a.key: a() for a in (CAdapter, CppAdapter, PythonAdapter, JavaScriptAdapter, HtmlAdapter, CssAdapter, SqlAdapter)}
