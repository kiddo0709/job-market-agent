"""Model set-up, retries and the fallback model."""

import os

from langchain.chat_models import init_chat_model
from langchain_core.rate_limiters import InMemoryRateLimiter

DEFAULT_MODEL = "google_genai:gemini-3.8-flash"
DEFAULT_FALLBACK = "google_genai:gemini-3.5-flash-lite"


def load_models():
    """Return [main, fallback] chat models named in the environment."""
    names = [os.getenv("MODEL") or DEFAULT_MODEL, os.getenv("FALLBACK_MODEL", DEFAULT_FALLBACK)]
    limiter = InMemoryRateLimiter(requests_per_second=0.15, max_bucket_size=3)  # about 9 a minute
    return [init_chat_model(n, temperature=0, max_retries=2, timeout=120, rate_limiter=limiter)
            for n in names if n]


def _require(value):
    """Some providers return None when the output does not match the schema."""
    if value is None:
        raise ValueError("model returned no structured output")
    return value


def structured(models, schema, prompt):
    """Ask for a Pydantic object; try each model twice before giving up."""
    chains = [(m.with_structured_output(schema) | _require).with_retry(stop_after_attempt=2) for m in models]
    chain = chains[0].with_fallbacks(chains[1:]) if len(chains) > 1 else chains[0]
    return chain.invoke(prompt)


def tool_calls(models, tools, prompt):
    """Let the model decide which tool calls to make."""
    chains = [m.bind_tools(tools).with_retry(stop_after_attempt=2) for m in models]
    chain = chains[0].with_fallbacks(chains[1:]) if len(chains) > 1 else chains[0]
    return chain.invoke(prompt).tool_calls
