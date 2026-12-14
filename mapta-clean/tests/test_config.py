"""Settings are built from an explicit mapping, never from a live os.environ."""

import logging
import sys

import pytest

from mapta.config import LLMSettings, SandboxSettings, Settings, TelegramSettings, load_dotenv
from mapta.domain import ConfigurationError


def test_missing_key_is_refused():
    with pytest.raises(ConfigurationError, match="LLM_API_KEY or OPENROUTER_API_KEY is not set"):
        LLMSettings.from_env({})


def test_openrouter_defaults():
    settings = LLMSettings.from_env({"OPENROUTER_API_KEY": "sk-or"})
    assert settings.base_url == "https://openrouter.ai/api/v1"
    assert settings.model == "openai/gpt-5"
    assert settings.track_cost is True


def test_any_openrouter_slug_is_accepted():
    settings = LLMSettings.from_env(
        {"OPENROUTER_API_KEY": "sk-or", "MODEL": "anthropic/claude-3.7-sonnet"}
    )
    assert settings.model == "anthropic/claude-3.7-sonnet"


def test_attribution_headers():
    settings = LLMSettings.from_env(
        {
            "OPENROUTER_API_KEY": "sk-or",
            "OPENROUTER_APP_NAME": "recon",
            "OPENROUTER_SITE_URL": "https://example.test",
        }
    )
    assert settings.default_headers == {
        "X-Title": "recon",
        "HTTP-Referer": "https://example.test",
    }


def test_site_url_header_is_omitted_when_unset():
    settings = LLMSettings.from_env({"OPENROUTER_API_KEY": "sk-or"})
    assert settings.default_headers == {"X-Title": "MAPTA"}


def test_reasoning_none_disables_the_field():
    settings = LLMSettings.from_env({"OPENROUTER_API_KEY": "sk-or"}, reasoning="none")
    assert settings.sends_reasoning is False


def test_cli_overrides_beat_the_environment():
    settings = LLMSettings.from_env(
        {"OPENROUTER_API_KEY": "sk-or", "MODEL": "env-model"}, model="cli-model"
    )
    assert settings.model == "cli-model"


def test_base_url_can_point_at_a_proxy():
    settings = LLMSettings.from_env(
        {"OPENROUTER_API_KEY": "sk-or", "OPENROUTER_BASE_URL": "https://proxy.test/v1/"}
    )
    assert settings.base_url == "https://proxy.test/v1"


def test_provider_routing_preferences_are_parsed():
    settings = LLMSettings.from_env(
        {
            "OPENROUTER_API_KEY": "sk-or",
            "OPENROUTER_PROVIDER_ORDER": "anthropic, google-vertex ,",
            "OPENROUTER_ALLOW_FALLBACKS": "0",
        }
    )
    assert settings.provider_order == ("anthropic", "google-vertex")
    assert settings.allow_fallbacks is False


def test_generic_names_win_over_the_legacy_ones():
    settings = LLMSettings.from_env(
        {
            "LLM_API_KEY": "generic",
            "OPENROUTER_API_KEY": "legacy",
            "LLM_MODEL": "google/gemini-2.5-pro",
            "MODEL": "legacy-model",
            "LLM_BASE_URL": "https://gw.test/v1",
            "OPENROUTER_BASE_URL": "https://legacy.test/v1",
            "LLM_REASONING_EFFORT": "LOW",
            "LLM_MAX_TOKENS": "4000",
            "LLM_STRICT_TOOLS": "0",
        }
    )
    assert settings.provider == "openrouter"
    assert settings.api_key == "generic"
    assert settings.model == "google/gemini-2.5-pro"
    assert settings.base_url == "https://gw.test/v1"
    assert settings.reasoning_effort == "low"
    assert settings.max_tokens == 4000
    assert settings.strict_tools is False


def test_deepseek_defaults():
    settings = LLMSettings.from_env({"LLM_PROVIDER": "DeepSeek", "LLM_API_KEY": "sk-ds"})
    assert settings.provider == "deepseek"
    assert settings.label == "DeepSeek"
    assert settings.base_url == "https://api.deepseek.com"
    assert settings.model == "deepseek-flash"
    assert settings.strict_tools is False
    assert settings.default_headers == {}


def test_deepseek_accepts_its_own_key_name():
    settings = LLMSettings.from_env({"LLM_PROVIDER": "deepseek", "DEEPSEEK_API_KEY": "sk-ds"})
    assert settings.api_key == "sk-ds"


def test_deepseek_ignores_openrouter_only_names():
    with pytest.raises(ConfigurationError, match="LLM_API_KEY or DEEPSEEK_API_KEY"):
        LLMSettings.from_env({"LLM_PROVIDER": "deepseek", "OPENROUTER_API_KEY": "sk-or"})
    settings = LLMSettings.from_env(
        {
            "LLM_PROVIDER": "deepseek",
            "LLM_API_KEY": "sk-ds",
            "OPENROUTER_BASE_URL": "https://openrouter.ai/api/v1",
        }
    )
    assert settings.base_url == "https://api.deepseek.com"


def test_deepseek_beta_endpoint_turns_strict_on():
    settings = LLMSettings.from_env(
        {
            "LLM_PROVIDER": "deepseek",
            "LLM_API_KEY": "sk-ds",
            "LLM_BASE_URL": "https://api.deepseek.com/beta",
        }
    )
    assert settings.strict_tools is True


def test_openai_compatible_needs_an_endpoint_and_a_model():
    with pytest.raises(ConfigurationError, match="set LLM_BASE_URL and LLM_MODEL"):
        LLMSettings.from_env({"LLM_PROVIDER": "openai-compatible", "LLM_API_KEY": "k"})
    settings = LLMSettings.from_env(
        {
            "LLM_PROVIDER": "openai-compatible",
            "LLM_API_KEY": "k",
            "LLM_BASE_URL": "http://localhost:8000/v1",
            "LLM_MODEL": "qwen3",
        }
    )
    assert (settings.base_url, settings.model) == ("http://localhost:8000/v1", "qwen3")


def test_unknown_provider_is_refused():
    with pytest.raises(ConfigurationError, match="LLM_PROVIDER='mistral' is not supported"):
        LLMSettings.from_env({"LLM_PROVIDER": "mistral", "LLM_API_KEY": "k"})


def test_a_bad_max_tokens_names_the_variable_that_was_set():
    with pytest.raises(ConfigurationError, match="LLM_MAX_TOKENS='lots'"):
        LLMSettings.from_env({"LLM_API_KEY": "k", "LLM_MAX_TOKENS": "lots"})


def test_telegram_needs_both_a_token_and_a_chat():
    assert TelegramSettings.from_env({"TELEGRAM_BOT_TOKEN": "123:abc"}).enabled is False
    assert TelegramSettings.from_env({"TELEGRAM_CHAT_ID": "-100"}).enabled is False
    assert (
        TelegramSettings.from_env(
            {"TELEGRAM_BOT_TOKEN": "123:abc", "TELEGRAM_CHAT_ID": "-100"}
        ).enabled
        is True
    )


def test_telegram_forum_topic_is_parsed():
    settings = TelegramSettings.from_env({"TELEGRAM_MESSAGE_THREAD_ID": "7"})
    assert settings.message_thread_id == 7


def test_telegram_ignores_a_non_numeric_topic():
    settings = TelegramSettings.from_env({"TELEGRAM_MESSAGE_THREAD_ID": "abc"})
    assert settings.message_thread_id is None


def test_sandbox_factory_env_var_is_still_honoured():
    settings = SandboxSettings.from_env({"SANDBOX_FACTORY": "my_provider:create"})
    assert settings.provider == "my_provider:create"


def test_full_settings_assemble():
    settings = Settings.from_env({"OPENROUTER_API_KEY": "sk-or", "MAX_ROUNDS": "7"})
    assert settings.scan.max_rounds == 7
    assert settings.telegram.enabled is False


def test_dotenv_is_found_from_the_working_directory(tmp_path, monkeypatch):
    """Not from wherever the package happens to be installed."""
    pytest.importorskip("dotenv")
    (tmp_path / "nested").mkdir()
    (tmp_path / ".env").write_text("LLM_PROVIDER=deepseek\nLLM_API_KEY=sk-ds\n")
    monkeypatch.chdir(tmp_path / "nested")  # a subdirectory still finds it
    for name in ("LLM_PROVIDER", "LLM_API_KEY", "LLM_MODEL", "LLM_BASE_URL", "MODEL"):
        monkeypatch.delenv(name, raising=False)

    assert load_dotenv() == str(tmp_path / ".env")
    assert LLMSettings.from_env().provider == "deepseek"


def test_no_dotenv_is_not_an_error(tmp_path, monkeypatch):
    pytest.importorskip("dotenv")
    monkeypatch.chdir(tmp_path)
    assert load_dotenv() is None


def test_an_unread_dotenv_says_so(tmp_path, monkeypatch, caplog):
    """Without python-dotenv the file is ignored; silence made that look unset."""
    (tmp_path / ".env").write_text("LLM_PROVIDER=openrouter\n")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setitem(sys.modules, "dotenv", None)
    with caplog.at_level(logging.WARNING):
        assert load_dotenv() is None
    assert "python-dotenv is not installed" in caplog.text
