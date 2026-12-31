"""Deterministic, explainable baseline intent classifier."""
import re
from pie.intelligence.types import IntentResult

TASK_TERMS = {
    "explain": ["explain", "what is", "describe", "meaning of", "how does"],
    "teach": ["teach", "learn", "lesson", "from zero", "from scratch", "course"],
    "generate": ["write", "generate", "create", "build", "implement", "make a"],
    "debug": ["debug", "fix", "error", "exception", "not working", "bug", "fails"],
    "review": ["review", "inspect", "check my code", "audit"],
    "optimise": ["optimise", "optimize", "performance", "faster", "efficient"],
    "translate": ["translate", "in kinyarwanda", "in french", "in swahili"],
    "analyse": ["analyse", "analyze", "dataset", "data analysis", "interpret"],
    "test": ["test", "unit test", "integration test", "assertion"],
    "document": ["document", "documentation", "readme", "docstring"],
    "design": ["design", "architecture", "schema", "system design"],
    "calculate": ["calculate", "compute", "formula", "numerical"],
    "compare": ["compare", "difference between", "versus", " vs "],
    "research": ["research", "latest", "references", "sources"]
}

DOMAIN_TERMS = {
    "data_science_and_data_analysis": ["pandas", "numpy", "dataset", "statistics", "probability", "regression", "dataframe", "visualisation", "visualization", "mean", "median"],
    "web_development": ["html", "css", "react", "next.js", "node.js", "flask", "django", "fastapi", "website", "frontend", "backend", "http", "rest api"],
    "software_engineering": ["python", "java", "javascript", "typescript", "c programming", "c++", "rust", "go", "algorithm", "pointer", "array", "class", "function", "programming"],
    "operating_systems_and_computer_architecture": ["linux", "kernel", "process", "thread", "memory management", "cpu", "assembly", "filesystem", "shell", "scheduler"],
    "database_engineering": ["sql", "postgresql", "sqlite", "mysql", "mongodb", "database", "query", "index", "transaction", "schema"],
    "networking_and_distributed_systems": ["tcp", "ip address", "dns", "dhcp", "routing", "switching", "socket", "mqtt", "bluetooth", "wifi", "distributed"],
    "artificial_intelligence_and_computational_intelligence": ["artificial intelligence", "machine learning", "neural network", "llm", "embedding", "rag", "vector database", "tokenisation", "agent"],
    "embedded_systems_and_systems_programming": ["esp32", "arduino", "stm32", "microcontroller", "firmware", "gpio", "adc", "dac", "pwm", "uart", "spi", "i2c", "sensor", "rtos"]
}

TOPIC_HINTS = {
    "pointers": ["pointer", "dereference", "address of"],
    "arrays": ["array", "list", "index"],
    "sql": ["sql", "query", "select", "join"],
    "networking": ["tcp", "dns", "routing", "socket", "http"],
    "embedded": ["esp32", "arduino", "gpio", "adc", "sensor"],
    "machine-learning": ["machine learning", "neural network", "regression", "classifier"],
    "debugging": ["debug", "error", "exception", "bug"]
}


def _language_hint(text: str, requested: str | None) -> str:
    if requested:
        return requested.lower()
    low = text.lower()
    if any(x in low for x in ["kinyarwanda", " mu kinyarwanda", "ururimi rw'ikinyarwanda"]):
        return "rw"
    if " en français" in low or "en francais" in low or "français" in low:
        return "fr"
    if "kiswahili" in low or " kwa kiswahili" in low:
        return "sw"
    return "en"


def classify_intent(text: str, *, language: str | None = None) -> IntentResult:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("query must be a non-empty string")
    low = re.sub(r"\s+", " ", text.lower())
    task_scores = {task: sum(1 for term in terms if term in low)
                   for task, terms in TASK_TERMS.items()}
    task = max(task_scores, key=task_scores.get)
    task_score = task_scores[task]
    if task_score == 0:
        task, task_score = "explain", 0

    domain_scores = {domain: sum(1 for term in terms if term in low)
                     for domain, terms in DOMAIN_TERMS.items()}
    department = max(domain_scores, key=domain_scores.get)
    max_domain = domain_scores[department]
    if max_domain == 0:
        department = "software_engineering"

    difficulty = "beginner"
    if any(term in low for term in ["advanced", "optimise", "optimize", "concurrency", "kernel internals"]):
        difficulty = "advanced"
    elif any(term in low for term in ["intermediate", "design pattern", "architecture", "database index"]):
        difficulty = "intermediate"

    topics = tuple(topic for topic, terms in TOPIC_HINTS.items()
                   if any(term in low for term in terms))
    confidence = min(0.95, 0.35 + (0.12 * task_score) + (0.10 * max_domain))
    reasons = (f"task keyword matches: {task_score}",
               f"department keyword matches: {max_domain}")
    return IntentResult(task, department, topics, difficulty,
                        _language_hint(text, language), confidence, reasons)
