"""The common interface of every language adapter."""
from pie.builtin import analyze, explain, generators, library
from pie.builtin.natural import guess
from pie.builtin.validate import validate
from pie.code.errors import classify_error


class LanguageAdapter:
    name = key = runner = ""
    extension = ""
    topics = ()

    def identify(self, code):
        return guess(code) == self.key

    def knowledge(self):
        return [e for e in library.examples() if e["language"] == self.key]

    def documentation(self, topic):
        return [e for _, e in library.search(topic, language=self.key)]

    def generate(self, request):
        return generators.build(request, self.key)

    def explain(self, code):
        return explain.explain(code, self.key)

    def analyse(self, code):
        return analyze.pattern_findings(code, self.key)

    def validate(self, code):
        return validate(code, self.key)

    def tests(self, code):
        return {"kind": "plan", "cases": ["a normal input", "the smallest and largest values", "empty input",
                                          "wrong input (text where a number is expected)"]}

    def can_execute(self, sandbox):
        return bool(self.runner) and sandbox is not None

    def classify_error(self, message):
        d = classify_error(message)
        return {"category": d.code, "suggestion": d.suggestion}
