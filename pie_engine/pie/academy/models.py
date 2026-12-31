from dataclasses import dataclass, field
from typing import Optional

@dataclass(frozen=True)
class Exercise:
    id: str
    title: str
    prompt: str
    language: str
    starter_code: str = ""
    expected_concepts: tuple[str, ...] = ()
    hints: tuple[str, ...] = ()
    difficulty: str = "beginner"
    max_score: int = 100

@dataclass(frozen=True)
class Lesson:
    id: str
    title: str
    summary: str
    content: str
    order: int
    objectives: tuple[str, ...] = ()
    exercise_ids: tuple[str, ...] = ()

@dataclass(frozen=True)
class Course:
    id: str
    title: str
    description: str
    language: str
    level: str
    lessons: tuple[Lesson, ...] = ()
    tags: tuple[str, ...] = ()

@dataclass(frozen=True)
class Submission:
    learner_id: str
    exercise_id: str
    source_code: str
    language: str
    submitted_at: Optional[str] = None

@dataclass(frozen=True)
class Assessment:
    score: int
    max_score: int
    passed: bool
    feedback: tuple[str, ...] = ()
    checks: dict = field(default_factory=dict)
