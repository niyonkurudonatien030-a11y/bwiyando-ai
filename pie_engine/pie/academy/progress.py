from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone

@dataclass
class LearnerProgress:
    learner_id: str
    completed_lessons: set[str] = field(default_factory=set)
    exercise_scores: dict[str, int] = field(default_factory=dict)
    attempts: dict[str, int] = field(default_factory=dict)
    updated_at: str = ""

class ProgressStore(ABC):
    @abstractmethod
    def get(self, learner_id: str) -> LearnerProgress:
        raise NotImplementedError

    @abstractmethod
    def save(self, progress: LearnerProgress) -> None:
        raise NotImplementedError

class InMemoryProgressStore(ProgressStore):
    """Development/test store only. Use a durable database adapter in production."""
    def __init__(self):
        self._data = {}

    def get(self, learner_id: str) -> LearnerProgress:
        current = self._data.get(learner_id)
        if current is None:
            return LearnerProgress(learner_id=learner_id)
        return LearnerProgress(
            learner_id=current.learner_id,
            completed_lessons=set(current.completed_lessons),
            exercise_scores=dict(current.exercise_scores),
            attempts=dict(current.attempts),
            updated_at=current.updated_at,
        )

    def save(self, progress: LearnerProgress) -> None:
        progress.updated_at = datetime.now(timezone.utc).isoformat()
        self._data[progress.learner_id] = self.get_copy(progress)

    @staticmethod
    def get_copy(p):
        return LearnerProgress(
            learner_id=p.learner_id,
            completed_lessons=set(p.completed_lessons),
            exercise_scores=dict(p.exercise_scores),
            attempts=dict(p.attempts),
            updated_at=p.updated_at,
        )

def record_lesson_completion(store: ProgressStore, learner_id: str, lesson_id: str):
    if not learner_id.strip() or not lesson_id.strip():
        raise ValueError("learner_id and lesson_id are required")
    progress = store.get(learner_id)
    progress.completed_lessons.add(lesson_id)
    store.save(progress)
    return progress

def record_exercise_attempt(store: ProgressStore, learner_id: str, exercise_id: str, score: int):
    if not 0 <= score <= 100:
        raise ValueError("score must be between 0 and 100")
    progress = store.get(learner_id)
    progress.attempts[exercise_id] = progress.attempts.get(exercise_id, 0) + 1
    progress.exercise_scores[exercise_id] = max(score, progress.exercise_scores.get(exercise_id, 0))
    store.save(progress)
    return progress
