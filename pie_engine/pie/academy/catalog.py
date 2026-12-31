from .models import Course, Exercise

class CatalogError(ValueError):
    pass

class CourseCatalog:
    """Small in-memory catalogue; persistence adapters can implement this contract later."""
    def __init__(self):
        self._courses = {}
        self._exercises = {}

    def add_course(self, course: Course):
        if course.id in self._courses:
            raise CatalogError(f"Duplicate course id: {course.id}")
        if not course.id.strip() or not course.title.strip():
            raise CatalogError("Course id and title are required")
        lesson_ids = [lesson.id for lesson in course.lessons]
        if len(lesson_ids) != len(set(lesson_ids)):
            raise CatalogError("Lesson ids must be unique within a course")
        self._courses[course.id] = course

    def add_exercise(self, exercise: Exercise):
        if exercise.id in self._exercises:
            raise CatalogError(f"Duplicate exercise id: {exercise.id}")
        if exercise.max_score <= 0:
            raise CatalogError("Exercise max_score must be positive")
        self._exercises[exercise.id] = exercise

    def get_course(self, course_id: str) -> Course:
        try:
            return self._courses[course_id]
        except KeyError as exc:
            raise CatalogError(f"Course not found: {course_id}") from exc

    def get_exercise(self, exercise_id: str) -> Exercise:
        try:
            return self._exercises[exercise_id]
        except KeyError as exc:
            raise CatalogError(f"Exercise not found: {exercise_id}") from exc

    def list_courses(self, language=None, level=None):
        values = sorted(self._courses.values(), key=lambda c: c.title.casefold())
        if language:
            values = [c for c in values if c.language.casefold() == language.casefold()]
        if level:
            values = [c for c in values if c.level.casefold() == level.casefold()]
        return values
