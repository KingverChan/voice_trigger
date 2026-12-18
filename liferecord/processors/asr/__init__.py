from .base import ASREngine


def create_asr(cfg: dict) -> ASREngine:
    """Build the ASR engine named by [asr].provider."""
    provider = cfg.get("provider", "deepseek")
    if provider == "deepseek":
        from .deepseek import DeepSeekASR
        return DeepSeekASR(cfg.get("api_key", ""))
    raise ValueError(f"Unknown ASR provider: {provider}")
