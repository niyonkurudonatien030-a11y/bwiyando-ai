"""Environment-based AI configuration helpers."""
import os

def provider_config_from_env(prefix="PIE_AI_"):
    return {
        "base_url": os.getenv(prefix + "BASE_URL", ""),
        "api_key": os.getenv(prefix + "API_KEY", ""),
        "model": os.getenv(prefix + "MODEL", ""),
        "timeout": int(os.getenv(prefix + "TIMEOUT", "30")),
    }

def validate_provider_config(config):
    missing = [key for key in ("base_url", "api_key", "model") if not config.get(key)]
    if missing:
        raise ValueError("Missing AI configuration: " + ", ".join(missing))
    if not str(config["base_url"]).startswith("https://"):
        raise ValueError("AI provider URL must use HTTPS")
    return True
