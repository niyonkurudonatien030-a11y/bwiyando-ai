def recommend_next(course, progress):
    """Return the first incomplete lesson in course order, or None."""
    lessons = sorted(course.lessons, key=lambda lesson: (lesson.order, lesson.id))
    for lesson in lessons:
        if lesson.id not in progress.completed_lessons:
            return lesson
    return None

def course_completion(course, progress):
    total = len(course.lessons)
    if total == 0:
        return {"completed": 0, "total": 0, "percent": 0}
    completed = sum(1 for lesson in course.lessons if lesson.id in progress.completed_lessons)
    return {"completed": completed, "total": total, "percent": round(completed * 100 / total)}
