"""A small example course used by tests and local demonstrations."""
from .models import Course, Lesson, Exercise

intro = Lesson(
    id="py-01", title="First steps with Python",
    summary="Understand statements and output.",
    content="A program is a set of instructions. The print function displays a value.",
    order=1, objectives=("Run a simple program", "Use print"),
    exercise_ids=("py-ex-01",),
)
variables = Lesson(
    id="py-02", title="Variables",
    summary="Give names to values.",
    content="A variable associates a name with a value, such as count = 3.",
    order=2, objectives=("Create a variable", "Read a variable"),
)
course = Course(
    id="python-foundations", title="Python Foundations",
    description="A beginner-friendly introduction to programming.",
    language="en", level="beginner",
    lessons=(intro, variables), tags=("python", "programming", "beginner"),
)
exercise = Exercise(
    id="py-ex-01", title="Display a greeting",
    prompt="Write a Python program that displays Hello, world!",
    language="python", starter_code="",
    expected_concepts=("print",), hints=("Use the print function.",),
)
