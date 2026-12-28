"""Checks that bad settings stop the app, and that keys are never printed."""

import pytest
from pydantic import ValidationError

from shield.config import Settings


def load_settings():
    # _env_file=None ignores the real .env file, so the result is always the same.
    return Settings(_env_file=None)


def test_good_key_is_accepted(monkeypatch):
    monkeypatch.setenv("SHIELD_API_KEY", "a" * 32)
    assert load_settings().shield_api_key.get_secret_value() == "a" * 32


def test_missing_key_is_refused(monkeypatch):
    monkeypatch.delenv("SHIELD_API_KEY")
    with pytest.raises(ValidationError):
        load_settings()


def test_short_key_is_refused_without_printing_it(monkeypatch):
    monkeypatch.setenv("SHIELD_API_KEY", "my-short-secret")
    with pytest.raises(ValidationError) as error:
        load_settings()
    assert "my-short-secret" not in str(error.value)


def test_printing_settings_hides_the_key(monkeypatch):
    monkeypatch.setenv("SHIELD_API_KEY", "a" * 32)
    monkeypatch.setenv("LLM_API_KEY", "b" * 32)
    monkeypatch.setenv("POSTGRES_PASSWORD", "c" * 32)
    printed = str(load_settings())
    assert "a" * 32 not in printed
    assert "b" * 32 not in printed
    assert "c" * 32 not in printed


@pytest.mark.parametrize("name", ["LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"])
@pytest.mark.parametrize("value", [None, ""])
def test_missing_or_empty_llm_setting_is_refused(monkeypatch, name, value):
    if value is None:
        monkeypatch.delenv(name)
    else:
        monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError):
        load_settings()


@pytest.mark.parametrize("password", [None, "", "change-me"])
def test_missing_or_weak_database_password_is_refused(monkeypatch, password):
    if password is None:
        monkeypatch.delenv("POSTGRES_PASSWORD")
    else:
        monkeypatch.setenv("POSTGRES_PASSWORD", password)
    with pytest.raises(ValidationError):
        load_settings()


@pytest.mark.parametrize(
    "url", ["https://llm.example.com/v1", "http://localhost:11434/v1", "http://127.0.0.1:11434/v1"]
)
def test_safe_llm_address_is_accepted(monkeypatch, url):
    monkeypatch.setenv("LLM_BASE_URL", url)
    assert str(load_settings().llm_base_url) == url


@pytest.mark.parametrize(
    "url", ["http://llm.example.com/v1", "http://localhost.example.com/v1", "not a url"]
)
def test_unsafe_llm_address_is_refused(monkeypatch, url):
    monkeypatch.setenv("LLM_BASE_URL", url)
    with pytest.raises(ValidationError):
        load_settings()
