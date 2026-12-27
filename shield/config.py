"""Reads the app's settings from environment variables or the .env file."""

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Every setting the app needs. The app won't start if one is missing or wrong."""

    model_config = SettingsConfigDict(
        env_file=".env",
        # Without this, an error about a bad key would print the key itself,
        # and error messages often end up in log files.
        hide_input_in_errors=True,
    )

    # The password that apps must send to use this proxy.
    # SecretStr shows ******** if someone prints it by accident.
    # 32 characters is long enough that nobody can guess it.
    shield_api_key: SecretStr = Field(min_length=32)
