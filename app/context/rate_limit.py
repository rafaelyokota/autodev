"""Detecta rate-limit e faz fallback para outro modelo."""

RATE_LIMIT_INDICATORS = [
    "rate limit", "too many requests", "try again later",
    "quota exceeded", "limit exceeded", "slow down",
    "temporarily unavailable", "429", "capacity",
]


def is_rate_limited(response: str) -> bool:
    """Verifica se a resposta indica rate-limit."""
    if not response:
        return True  # Resposta vazia = possível bloqueio
    lower = response.lower()
    return any(indicator in lower for indicator in RATE_LIMIT_INDICATORS)


def get_fallback_model(current_model: str, available_models: list[str]) -> str | None:
    """Retorna próximo modelo disponível para fallback."""
    # Ordem de preferência para fallback
    priority = ["gemini", "chatgpt", "mistral", "huggingchat", "phind", "you", "groq", "perplexity"]
    for model in priority:
        if model != current_model and model in available_models:
            return model
    return None
