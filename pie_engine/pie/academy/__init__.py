"""Provider-independent programming academy."""
from .models import Course, Lesson, Exercise, Submission, Assessment
from .catalog import CourseCatalog, CatalogError
from .progress import ProgressStore, InMemoryProgressStore
from .assessment import assess_submission, AssessmentPolicy
from .pathways import recommend_next

__all__ = [
    "Course", "Lesson", "Exercise", "Submission", "Assessment",
    "CourseCatalog", "CatalogError", "ProgressStore", "InMemoryProgressStore",
    "assess_submission", "AssessmentPolicy", "recommend_next",
]
