from dataclasses import dataclass
from .models import Exercise, Submission, Assessment

@dataclass(frozen=True)
class AssessmentPolicy:
    pass_percent: int = 70
    require_nonempty_code: bool = True
    max_source_bytes: int = 256_000

    def __post_init__(self):
        if not 0 <= self.pass_percent <= 100:
            raise ValueError("pass_percent must be between 0 and 100")
        if self.max_source_bytes < 1:
            raise ValueError("max_source_bytes must be positive")

def assess_submission(exercise: Exercise, submission: Submission,
                      policy: AssessmentPolicy = AssessmentPolicy()) -> Assessment:
    feedback = []
    checks = {}
    code = submission.source_code or ""
    valid_language = submission.language.casefold() == exercise.language.casefold()
    checks["language_matches"] = valid_language
    if not valid_language:
        feedback.append(f"Use {exercise.language} for this exercise.")
    nonempty = bool(code.strip())
    checks["nonempty"] = nonempty
    if policy.require_nonempty_code and not nonempty:
        feedback.append("Submit some code before requesting assessment.")
    within_limit = len(code.encode("utf-8")) <= policy.max_source_bytes
    checks["source_size_ok"] = within_limit
    if not within_limit:
        feedback.append("The submitted source exceeds the allowed size.")
    # This is a structural starter assessment, not proof of correctness.
    concept_hits = []
    lowered = code.casefold()
    for concept in exercise.expected_concepts:
        hit = concept.casefold() in lowered
        concept_hits.append(hit)
    checks["concepts"] = {
        concept: hit for concept, hit in zip(exercise.expected_concepts, concept_hits)
    }
    base = 40 if valid_language and nonempty and within_limit else 0
    if exercise.expected_concepts:
        base += int(60 * sum(concept_hits) / len(concept_hits))
    else:
        base += 60 if base else 0
    score = min(exercise.max_score, round(base * exercise.max_score / 100))
    passed = score >= exercise.max_score * policy.pass_percent / 100 and valid_language and within_limit
    if passed:
        feedback.append("Good progress. Review the solution and explain why it works.")
    elif valid_language and nonempty and within_limit:
        feedback.append("Review the required concepts and improve the solution.")
    feedback.append("Automated concept matching is a preliminary check, not a full correctness verdict.")
    return Assessment(score=score, max_score=exercise.max_score, passed=passed,
                      feedback=tuple(feedback), checks=checks)
