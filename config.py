"""Configuração do modelo, compartilhada pelos agentes."""
import os

from agno.models.google import Gemini


def modelo() -> Gemini:
    return Gemini(
        id=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        retries=3,
        delay_between_retries=5,
        exponential_backoff=True,
    )
