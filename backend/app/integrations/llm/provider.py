"""LLM provider integration supporting Anthropic and Google Gemini models with fallback and structured output."""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List, Optional, Sequence, Type, TypeVar, Union

from ...config.settings import settings

logger = logging.getLogger(__name__)

# Fallback type definitions if LangChain is not installed in the local environment
try:
    from langchain_core.language_models.chat_models import BaseChatModel
    from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
    from langchain_core.outputs import ChatGeneration, ChatResult
except ImportError:
    class BaseChatModel:  # type: ignore[no-redef]
        """Placeholder for LangChain BaseChatModel when langchain_core is not installed."""
        def with_structured_output(self, schema: Any, **kwargs: Any) -> Any:
            return self

        def with_fallbacks(self, fallbacks: Sequence[Any], **kwargs: Any) -> Any:
            return self

        def invoke(self, input: Any, **kwargs: Any) -> Any:
            raise NotImplementedError("langchain is not installed. Please run 'pip install -r backend/requirements.txt'")

        async def ainvoke(self, input: Any, **kwargs: Any) -> Any:
            raise NotImplementedError("langchain is not installed. Please run 'pip install -r backend/requirements.txt'")

    class BaseMessage:  # type: ignore[no-redef]
        content: str = ""

    class HumanMessage(BaseMessage):  # type: ignore[no-redef]
        def __init__(self, content: str, **kwargs: Any):
            self.content = content

    class AIMessage(BaseMessage):  # type: ignore[no-redef]
        def __init__(self, content: str, **kwargs: Any):
            self.content = content

    class SystemMessage(BaseMessage):  # type: ignore[no-redef]
        def __init__(self, content: str, **kwargs: Any):
            self.content = content

    ChatGeneration = Any  # type: ignore[misc, assignment]
    ChatResult = Any  # type: ignore[misc, assignment]

try:
    from langchain_anthropic import ChatAnthropic
except ImportError:
    ChatAnthropic = None  # type: ignore[assignment, misc]

try:
    from langchain_google_genai import ChatGoogleGenerativeAI
except ImportError:
    ChatGoogleGenerativeAI = None  # type: ignore[assignment, misc]


class FallbackChatModelWrapper:
    """Wrapper that provides dynamic primary-to-fallback execution and structured output."""

    def __init__(self, primary: Any, fallback: Optional[Any] = None) -> None:
        self.primary = primary
        self.fallback = fallback

    async def ainvoke(self, input: Any, **kwargs: Any) -> Any:
        """Asynchronously invoke primary model with automatic fallback on failure."""
        try:
            return await self.primary.ainvoke(input, **kwargs)
        except Exception as primary_exc:
            if self.fallback is not None:
                logger.warning(
                    "Primary LLM invocation failed (%s: %s). Falling back to alternative model.",
                    type(primary_exc).__name__,
                    primary_exc,
                )
                return await self.fallback.ainvoke(input, **kwargs)
            logger.error("Primary LLM invocation failed and no fallback is available: %s", primary_exc)
            raise

    def invoke(self, input: Any, **kwargs: Any) -> Any:
        """Synchronously invoke primary model with automatic fallback on failure."""
        try:
            return self.primary.invoke(input, **kwargs)
        except Exception as primary_exc:
            if self.fallback is not None:
                logger.warning(
                    "Primary LLM invocation failed (%s: %s). Falling back to alternative model.",
                    type(primary_exc).__name__,
                    primary_exc,
                )
                return self.fallback.invoke(input, **kwargs)
            logger.error("Primary LLM invocation failed and no fallback is available: %s", primary_exc)
            raise

    def with_structured_output(self, schema: Any, **kwargs: Any) -> Any:
        """Return a structured output runner with fallback if supported."""
        structured_primary = getattr(self.primary, "with_structured_output", None)
        if callable(structured_primary):
            prim = structured_primary(schema, **kwargs)
            fb = None
            if self.fallback is not None:
                structured_fallback = getattr(self.fallback, "with_structured_output", None)
                if callable(structured_fallback):
                    fb = structured_fallback(schema, **kwargs)
            return FallbackChatModelWrapper(prim, fb)
        return self

    def __getattr__(self, name: str) -> Any:
        """Delegate attribute access to primary model."""
        return getattr(self.primary, name)


def _create_single_llm(
    provider: str,
    model: Optional[str] = None,
    temperature: float = 0.1,
    **kwargs: Any,
) -> BaseChatModel:
    """Instantiate a single LLM provider instance with credential validation."""
    provider_lower = provider.lower().strip()

    if provider_lower == "anthropic":
        if not settings.ANTHROPIC_API_KEY:
            raise ValueError(
                "Anthropic API key is missing. Please set ANTHROPIC_API_KEY in settings or environment."
            )
        if ChatAnthropic is None:
            raise ImportError(
                "langchain-anthropic is not installed. Please run 'pip install langchain-anthropic'."
            )
        model_name = model or "claude-sonnet-4-20250514"
        return ChatAnthropic(
            model=model_name,
            temperature=temperature,
            anthropic_api_key=settings.ANTHROPIC_API_KEY,
            **kwargs,
        )

    if provider_lower in ("google", "gemini"):
        if not settings.GOOGLE_API_KEY:
            raise ValueError(
                "Google API key is missing. Please set GOOGLE_API_KEY in settings or environment."
            )
        if ChatGoogleGenerativeAI is None:
            raise ImportError(
                "langchain-google-genai is not installed. Please run 'pip install langchain-google-genai'."
            )
        model_name = model or "gemini-1.5-pro"
        return ChatGoogleGenerativeAI(
            model=model_name,
            temperature=temperature,
            google_api_key=settings.GOOGLE_API_KEY,
            **kwargs,
        )

    raise ValueError(
        f"Unsupported LLM provider '{provider}'. Supported providers are 'anthropic' and 'google'."
    )


def get_llm(
    provider: str = "anthropic",
    model: str = "claude-sonnet-4-20250514",
    temperature: float = 0.1,
    enable_fallback: bool = True,
    **kwargs: Any,
) -> BaseChatModel:
    """Retrieve an initialized LLM chat model supporting Anthropic and Google Gemini.

    Features:
    - Primary provider initialization with parameters (provider, model, temperature).
    - Intelligent fallback logic:
      1. If primary credentials are missing but alternative exists, automatically routes to alternative.
      2. If both exist and enable_fallback is True, wraps model with automatic failure fallback.
    - Structured output support via .with_structured_output(schema).

    Args:
        provider: 'anthropic' or 'google'
        model: Model name string (e.g. 'claude-sonnet-4-20250514', 'gemini-1.5-pro')
        temperature: Sampling temperature (default: 0.1)
        enable_fallback: Whether to chain the alternative provider as runtime fallback
        **kwargs: Extra parameters passed to the underlying LangChain chat model

    Returns:
        BaseChatModel or FallbackChatModelWrapper conforming to BaseChatModel interface.
    """
    provider_norm = provider.lower().strip()
    alt_provider = "google" if provider_norm == "anthropic" else "anthropic"
    alt_model = "gemini-1.5-pro" if provider_norm == "anthropic" else "claude-sonnet-4-20250514"

    primary_key = settings.ANTHROPIC_API_KEY if provider_norm == "anthropic" else settings.GOOGLE_API_KEY
    alt_key = settings.GOOGLE_API_KEY if provider_norm == "anthropic" else settings.ANTHROPIC_API_KEY

    # Check if primary key is missing but alternative key exists
    if not primary_key and alt_key:
        logger.warning(
            "API key for '%s' is not set; falling back to '%s' provider.",
            provider_norm,
            alt_provider,
        )
        return _create_single_llm(
            provider=alt_provider,
            model=alt_model,
            temperature=temperature,
            **kwargs,
        )

    # If neither key is configured
    if not primary_key and not alt_key:
        raise ValueError(
            f"Neither ANTHROPIC_API_KEY nor GOOGLE_API_KEY is configured in settings. "
            f"Please set at least one valid API key in your environment or .env file."
        )

    # Initialize primary model
    primary_llm = _create_single_llm(
        provider=provider_norm,
        model=model,
        temperature=temperature,
        **kwargs,
    )

    # If fallback is requested and alternative key is available, create fallback chain
    if enable_fallback and alt_key:
        try:
            fallback_llm = _create_single_llm(
                provider=alt_provider,
                model=alt_model,
                temperature=temperature,
                **kwargs,
            )
            # Use FallbackChatModelWrapper to guarantee structured output compatibility and logging
            return FallbackChatModelWrapper(primary=primary_llm, fallback=fallback_llm)  # type: ignore[return-value]
        except Exception as e:
            logger.warning("Could not initialize fallback LLM provider '%s': %s", alt_provider, e)

    return primary_llm


def count_tokens(text: str, model: str = "claude-sonnet-4-20250514") -> int:
    """Calculate or estimate token count for the given text.

    Attempts to use `tiktoken` when available; otherwise applies a standard
    heuristic (~3.8 characters per token) with word-boundary awareness.

    Args:
        text: The text to count tokens for.
        model: Target model name for tokenizer selection.

    Returns:
        Integer count of tokens (>= 0).
    """
    if not text:
        return 0

    # 1. Attempt exact tokenizer via tiktoken
    try:
        import tiktoken
        try:
            encoding = tiktoken.encoding_for_model(model)
        except KeyError:
            encoding = tiktoken.get_encoding("cl100k_base")
        return len(encoding.encode(text))
    except Exception:
        pass

    # 2. Robust heuristic fallback
    char_count = len(text)
    word_count = len(text.split())
    # Blend character count and word count heuristics
    estimated = int((char_count / 3.8 + word_count * 1.3) / 2)
    return max(1, estimated)
