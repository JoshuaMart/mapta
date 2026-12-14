"""Configuration: every environment variable MAPTA reads, in one place.

Settings objects are immutable and built explicitly from a mapping, so tests
never have to mutate ``os.environ`` and the rest of the code never calls
``os.getenv``.
"""

import logging
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Self

from .domain import ConfigurationError

__all__ = [
    "PROVIDERS",
    "LLMSettings",
    "ReportSettings",
    "SandboxSettings",
    "ScanSettings",
    "Settings",
    "TelegramSettings",
    "load_dotenv",
]

type Env = Mapping[str, str]

logger = logging.getLogger(__name__)

#: Providers MAPTA knows how to talk to. All three speak Chat Completions; they
#: differ in their defaults and in how reasoning is requested.
PROVIDERS = ("openrouter", "deepseek", "openai-compatible")
DEFAULT_PROVIDER = "openrouter"

#: Per-provider defaults: (base URL, model, strict tool schemas).
#: ``openai-compatible`` has none: LLM_BASE_URL and LLM_MODEL are required.
_PROVIDER_DEFAULTS: dict[str, tuple[str, str, bool]] = {
    # Any slug from https://openrouter.ai/models works.
    "openrouter": ("https://openrouter.ai/api/v1", "openai/gpt-5", True),
    # DeepSeek honours `strict` only on its /beta endpoint, so it stays off here.
    "deepseek": ("https://api.deepseek.com", "deepseek-flash", False),
    "openai-compatible": ("", "", False),
}

#: Where to create a key, for the "key is not set" message.
_KEY_HINTS = {
    "openrouter": "https://openrouter.ai/keys",
    "deepseek": "https://platform.deepseek.com/api_keys",
    "openai-compatible": "your provider",
}

#: Kept for backwards compatibility: the OpenRouter defaults.
DEFAULT_BASE_URL, DEFAULT_MODEL, _ = _PROVIDER_DEFAULTS["openrouter"]


def _first(env: Env, *names: str) -> str | None:
    """The first non-empty value among ``names``: generic name first, legacy after."""
    for name in names:
        if value := env.get(name, "").strip():
            return value
    return None


def _pick(env: Env, *names: str) -> str:
    """The first of ``names`` that is set, so errors name the variable actually used."""
    return next((name for name in names if env.get(name, "").strip()), names[0])


def _number[T: (int, float)](env: Env, name: str, default: T, cast: type[T]) -> T:
    """Read a numeric setting, reporting a bad value as a configuration error."""
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        return cast(raw)
    except ValueError:
        raise ConfigurationError(
            f"{name}={raw!r} is not a valid {cast.__name__}."
        ) from None


def _flag(env: Env, name: str, default: bool) -> bool:
    raw = env.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _csv(raw: str | None) -> tuple[str, ...]:
    return tuple(part.strip() for part in (raw or "").split(",") if part.strip())


@dataclass(frozen=True, slots=True)
class LLMSettings:
    """Everything the Chat Completions adapter needs to issue a request.

    ``base_url``, ``model`` and ``strict_tools`` left unset take the provider's
    default; see :data:`_PROVIDER_DEFAULTS`.
    """

    api_key: str
    #: One of :data:`PROVIDERS`.
    provider: str = DEFAULT_PROVIDER
    model: str = ""
    base_url: str = ""
    reasoning_effort: str = "high"
    #: Output cap per answer. None leaves the provider's default in place;
    #: raise it when long tool-call arguments are being cut off.
    max_tokens: int | None = None
    #: None means the provider's default.
    strict_tools: bool | None = None
    # --- OpenRouter only -------------------------------------------------
    #: Sent as X-Title / HTTP-Referer, which OpenRouter uses for its rankings.
    app_name: str = "MAPTA"
    site_url: str | None = None
    #: Ask OpenRouter to return the generation's cost alongside token counts.
    track_cost: bool = True
    #: Optional upstream routing preference, e.g. ("anthropic", "google-vertex").
    provider_order: tuple[str, ...] = ()
    allow_fallbacks: bool = True

    def __post_init__(self) -> None:
        if self.provider not in PROVIDERS:
            raise ConfigurationError(
                f"LLM_PROVIDER={self.provider!r} is not supported; "
                f"pick one of: {', '.join(PROVIDERS)}."
            )
        base_url, model, strict = _PROVIDER_DEFAULTS[self.provider]
        # Frozen dataclass: fill the provider defaults in place, once.
        object.__setattr__(self, "base_url", (self.base_url or base_url).rstrip("/"))
        object.__setattr__(self, "model", self.model or model)
        if self.strict_tools is None:
            # DeepSeek's beta endpoint is the one that honours strict schemas.
            strict = strict or (
                self.provider == "deepseek" and self.base_url.endswith("/beta")
            )
            object.__setattr__(self, "strict_tools", strict)
        if not self.base_url or not self.model:
            raise ConfigurationError(
                f"LLM_PROVIDER={self.provider} has no default endpoint or model: "
                "set LLM_BASE_URL and LLM_MODEL."
            )

    @property
    def label(self) -> str:
        """Human-readable provider name, for logs and errors."""
        return {
            "openrouter": "OpenRouter",
            "deepseek": "DeepSeek",
            "openai-compatible": "OpenAI-compatible",
        }[self.provider]

    @property
    def sends_reasoning(self) -> bool:
        """False for models that reject a reasoning field."""
        return self.reasoning_effort not in ("none", "off", "")

    @property
    def default_headers(self) -> dict[str, str]:
        if self.provider != "openrouter":
            return {}
        headers = {"X-Title": self.app_name}
        if self.site_url:
            headers["HTTP-Referer"] = self.site_url
        return headers

    @classmethod
    def from_env(
        cls,
        env: Env | None = None,
        *,
        model: str | None = None,
        reasoning: str | None = None,
    ) -> Self:
        """Build settings from the environment, with CLI overrides on top.

        Generic ``LLM_*`` names win; the older provider-specific names
        (``OPENROUTER_API_KEY``, ``MODEL``, ...) are still read as fallbacks.
        """
        env = os.environ if env is None else env

        provider = (_first(env, "LLM_PROVIDER") or DEFAULT_PROVIDER).lower()
        if provider not in PROVIDERS:
            raise ConfigurationError(
                f"LLM_PROVIDER={provider!r} is not supported; "
                f"pick one of: {', '.join(PROVIDERS)}."
            )
        openrouter = provider == "openrouter"

        # Provider-specific legacy names apply only to the provider they name.
        legacy_key = {"openrouter": "OPENROUTER_API_KEY", "deepseek": "DEEPSEEK_API_KEY"}
        key_names = ("LLM_API_KEY", *([legacy_key[provider]] if provider in legacy_key else []))
        api_key = _first(env, *key_names)
        if not api_key:
            raise ConfigurationError(
                f"{' or '.join(key_names)} is not set. "
                f"Create a key at {_KEY_HINTS[provider]}, then export it or add it "
                "to a .env file (see .env.example)."
            )

        def openrouter_only(name: str) -> tuple[str, ...]:
            return (name,) if openrouter else ()

        strict_name = _pick(env, "LLM_STRICT_TOOLS", *openrouter_only("OPENROUTER_STRICT_TOOLS"))

        return cls(
            api_key=api_key,
            provider=provider,
            model=model or _first(env, "LLM_MODEL", "MODEL") or "",
            base_url=_first(env, "LLM_BASE_URL", *openrouter_only("OPENROUTER_BASE_URL")) or "",
            reasoning_effort=(
                reasoning or _first(env, "LLM_REASONING_EFFORT", "REASONING_EFFORT") or "high"
            ).lower(),
            # 0 and unset both mean "leave the provider default alone".
            max_tokens=_number(env, _pick(env, "LLM_MAX_TOKENS", "MAX_TOKENS"), 0, int) or None,
            # Unset means the provider's default.
            strict_tools=_flag(env, strict_name, True) if _first(env, strict_name) else None,
            app_name=env.get("OPENROUTER_APP_NAME", "MAPTA"),
            site_url=env.get("OPENROUTER_SITE_URL") or None,
            track_cost=_flag(env, "OPENROUTER_TRACK_COST", True),
            provider_order=_csv(env.get("OPENROUTER_PROVIDER_ORDER")),
            allow_fallbacks=_flag(env, "OPENROUTER_ALLOW_FALLBACKS", True),
        )


@dataclass(frozen=True, slots=True)
class SandboxSettings:
    """How to build the per-scan sandbox."""

    #: ``docker``, ``none``, or ``module:function`` for a third-party provider.
    provider: str = "docker"
    image: str = "python:3.14-slim"
    workdir: str = "/home/user"
    network: str = "bridge"
    memory: str = "2g"
    cpus: str = "2"
    pids_limit: str = "512"
    apt_packages: str = ""
    pip_packages: str = ""
    bootstrap: bool = True
    default_timeout: float = 120.0
    #: Ceiling for a timeout an agent asks for, so one command cannot hang a scan.
    max_timeout: float = 900.0

    @classmethod
    def from_env(cls, env: Env | None = None) -> Self:
        env = os.environ if env is None else env
        # SANDBOX_FACTORY stays supported for third-party providers.
        provider = env.get("SANDBOX_PROVIDER") or env.get("SANDBOX_FACTORY") or "docker"
        return cls(
            provider=provider.strip(),
            image=env.get("SANDBOX_IMAGE", "python:3.14-slim"),
            workdir=env.get("SANDBOX_WORKDIR", "/home/user"),
            network=env.get("SANDBOX_NETWORK", "bridge"),
            memory=env.get("SANDBOX_MEMORY", "2g"),
            cpus=env.get("SANDBOX_CPUS", "2"),
            pids_limit=env.get("SANDBOX_PIDS_LIMIT", "512"),
            apt_packages=env.get("SANDBOX_PACKAGES", ""),
            pip_packages=env.get("SANDBOX_PIP_PACKAGES", ""),
            bootstrap=not _flag(env, "SANDBOX_SKIP_BOOTSTRAP", False),
            default_timeout=_number(env, "SANDBOX_TIMEOUT", 120.0, float),
            max_timeout=_number(env, "SANDBOX_MAX_TIMEOUT", 900.0, float),
        )


@dataclass(frozen=True, slots=True)
class TelegramSettings:
    """Telegram Bot API reporting. Disabled when the bot is not configured."""

    bot_token: str | None = None
    chat_id: str | None = None
    #: Forum-topic id, for supergroups that use topics.
    message_thread_id: int | None = None
    #: Deliver without a notification sound.
    silent: bool = False
    api_root: str = "https://api.telegram.org"

    @property
    def enabled(self) -> bool:
        return bool(self.bot_token and self.chat_id)

    @classmethod
    def from_env(cls, env: Env | None = None) -> Self:
        env = os.environ if env is None else env
        thread = env.get("TELEGRAM_MESSAGE_THREAD_ID", "").strip()
        return cls(
            bot_token=env.get("TELEGRAM_BOT_TOKEN") or None,
            chat_id=env.get("TELEGRAM_CHAT_ID") or None,
            message_thread_id=int(thread) if thread.lstrip("-").isdigit() else None,
            silent=_flag(env, "TELEGRAM_SILENT", False),
            api_root=env.get("TELEGRAM_API_ROOT", "https://api.telegram.org").rstrip("/"),
        )


@dataclass(frozen=True, slots=True)
class ReportSettings:
    """Where reports and usage logs are written."""

    output_dir: str = "scan-results"

    @classmethod
    def from_env(cls, env: Env | None = None) -> Self:
        env = os.environ if env is None else env
        return cls(output_dir=env.get("OUTPUT_DIR", "scan-results"))


@dataclass(frozen=True, slots=True)
class ScanSettings:
    """Prompt and round budgets for a run."""

    system_prompt: str | None = None
    user_prompt: str | None = None
    sandbox_prompt: str | None = None
    validator_prompt: str | None = None
    #: Model rounds the whole scan may spend, nested agents included.
    max_rounds: int = 100
    max_concurrency: int = 0
    mailbox_enabled: bool = True

    @classmethod
    def from_env(cls, env: Env | None = None) -> Self:
        env = os.environ if env is None else env
        return cls(
            system_prompt=env.get("SYSTEM_PROMPT"),
            user_prompt=env.get("USER_PROMPT"),
            sandbox_prompt=env.get("SANDBOX_SYSTEM_PROMPT"),
            validator_prompt=env.get("VALIDATOR_SYSTEM_PROMPT"),
            max_rounds=_number(env, "MAX_ROUNDS", 100, int),
            max_concurrency=_number(env, "MAX_CONCURRENCY", 0, int),
            mailbox_enabled=_flag(env, "MAILBOX_ENABLED", True),
        )


@dataclass(frozen=True, slots=True)
class Settings:
    """The whole configuration, assembled once in the composition root."""

    llm: LLMSettings
    sandbox: SandboxSettings
    telegram: TelegramSettings
    reports: ReportSettings
    scan: ScanSettings

    @classmethod
    def from_env(
        cls,
        env: Env | None = None,
        *,
        model: str | None = None,
        reasoning: str | None = None,
    ) -> Self:
        env = os.environ if env is None else env
        return cls(
            llm=LLMSettings.from_env(env, model=model, reasoning=reasoning),
            sandbox=SandboxSettings.from_env(env),
            telegram=TelegramSettings.from_env(env),
            reports=ReportSettings.from_env(env),
            scan=ScanSettings.from_env(env),
        )


def load_dotenv() -> str | None:
    """Load the nearest .env, searching upwards from the working directory.

    Returns the file it read, so the caller can say which one it was.

    python-dotenv's own default starts at *this module's* directory, so the
    result depended on how MAPTA was installed: an editable checkout found the
    repo's .env, the same code in site-packages found nothing, silently.
    """
    try:
        from dotenv import find_dotenv
        from dotenv import load_dotenv as _load
    except ImportError:
        if Path(".env").is_file():
            # Logging is not configured this early, so this reaches stderr
            # through the lastResort handler. Silence is what would hide it.
            logger.warning(
                "A .env is present but python-dotenv is not installed, so none of it is "
                'being read. Install it with: pip install -e ".[dotenv]"'
            )
        return None
    path = find_dotenv(usecwd=True)
    if not path:
        return None
    _load(path)
    return path
