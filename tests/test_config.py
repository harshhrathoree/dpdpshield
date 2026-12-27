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
    assert "a" * 32 not in str(load_settings())
