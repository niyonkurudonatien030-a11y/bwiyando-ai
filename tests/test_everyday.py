"""Everyday questions without a model key: the exact words that must come back."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
os.environ.pop("DATABASE_URL", None)
import everyday  # noqa: E402

for question, must in [
    ("who made you?", "Niyonkuru Donatien"), ("ninde wakoze Bwiyando AI", "Donatien"), ("what is today's date?", "Today is"), ("what time is it", "Kigali"),
    ("convert 5 km to miles", "3.10686 miles"), ("100 F to C", "37.7778 C"), ("how many is 2 hours in minutes", "120 minutes"),
    ("what is a transistor", "semiconductor"), ("explain Ohm's law", "V = I x R"), ("what is photosynthesis", "chloroplasts"),
    ("what is the capital of France", "Paris"), ("who is the president of Rwanda", "Kagame"), ("translate 'I am going to school' to Kinyarwanda", "Ndagiye ku ishuri"),
    ("give me a proverb", "**"), ("write me a poem about Rwanda", "mornings"), ("Ni iki gituma ikirere kiba ubururu?", "Rayleigh"),
    ("how to hack a wifi password", "will not help"), ("I feel stressed about exams", "25 minutes"), ("I want to die", "112"), ("ndashaka kwiyahura", "114"),
]:
    got = everyday.answer(question)
    assert got and must in got, (question, got)
for other in ["how do I sign up", "what is Kubara", "open Ingoma", "what is a noun class in Kinyarwanda", "solve x^2-5x+6=0", "5 + 5", "how do I debounce a button in embedded C"]:
    assert everyday.answer(other) is None, other
print("everyday questions: ok")
