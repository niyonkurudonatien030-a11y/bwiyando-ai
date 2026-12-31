"""Server-owned language execution definitions. Never accept commands from clients."""
from dataclasses import dataclass
from typing import Tuple

@dataclass(frozen=True)
class LanguageSpec:
    key: str
    extension: str
    image_key: str
    command: Tuple[str, ...]

# Commands are fixed by the server; user input is written only to a source file.
LANGUAGES = {
    "python": LanguageSpec("python", ".py", "python", ("python", "-I", "-B", "/workspace/main.py")),
    "javascript": LanguageSpec("javascript", ".js", "node", ("node", "--disable-proto=throw", "/workspace/main.js")),
    "c": LanguageSpec("c", ".c", "gcc", ("sh", "-lc", "gcc -O0 -std=c11 /workspace/main.c -o /tmp/pie-main && /tmp/pie-main")),
    "cpp": LanguageSpec("cpp", ".cpp", "gpp", ("sh", "-lc", "g++ -O0 -std=c++20 /workspace/main.cpp -o /tmp/pie-main && /tmp/pie-main")),
}
