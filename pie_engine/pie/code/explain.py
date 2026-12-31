"""Structured explanation outline; model supplies the actual natural-language explanation."""
def explanation_checklist(code: str, language: str) -> list[str]:
    if not code.strip():
        raise ValueError("code must not be empty")
    return [
        f"Identify the purpose and execution model of this {language} program.",
        "Explain imports, declarations, variables and data types.",
        "Walk through control flow in source order.",
        "Explain important expressions and function calls.",
        "Trace a small concrete input through the program.",
        "Describe output, side effects, errors and edge cases.",
        "Suggest one small experiment the learner can perform."
    ]
