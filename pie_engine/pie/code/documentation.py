"""Documentation skeleton generation."""
def module_documentation(name: str, purpose: str, *, language: str) -> str:
    if not name.strip() or not purpose.strip():
        raise ValueError("name and purpose are required")
    return (f"# {name}\n\n## Purpose\n{purpose}\n\n"
            f"## Language\n{language}\n\n## Usage\nDescribe installation, configuration and a minimal example.\n\n"
            "## Inputs and outputs\nDocument parameters, return values and side effects.\n\n"
            "## Errors and limitations\nList expected failures, assumptions and known limitations.\n\n"
            "## Tests\nList automated tests and distinguish executed tests from proposed tests.\n")
