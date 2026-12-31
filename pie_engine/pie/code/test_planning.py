"""Test-generation guidance; generated tests must be reviewed before execution."""
def create_test_plan(language: str, source: str, user_goal: str = "") -> dict:
    if not source.strip():
        raise ValueError("source must not be empty")
    return {
        "language": language,
        "goal": user_goal,
        "test_categories": [
            "normal inputs and expected outputs",
            "boundary values and empty inputs",
            "invalid input and error handling",
            "state changes and side effects",
            "regression cases for reported bugs",
            "security-relevant input cases where applicable",
        ],
        "safety_note": "Generated tests are suggestions. Review them and run only in an appropriate isolated environment."
    }
