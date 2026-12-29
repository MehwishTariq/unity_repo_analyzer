from crewai import LLM

def get_llm(
    api_key: str,
    provider: str,
    model: str | None = None,
    **llm_options: object,
) -> LLM:
    """Instantiate an LLM from a provider, exact model identifier, and API key."""
    normalized_provider = provider.strip()
    if not normalized_provider:
        raise ValueError("provider is required")
    if not api_key:
        raise ValueError("api_key is required")
    if not model or not model.strip():
        raise ValueError(f"model is required for {normalized_provider}")

    return LLM(
        model=model.strip(),
        api_key=api_key,
        **llm_options,
    )
        