"""Reads the app's settings from environment variables or the .env file."""

from pydantic import Field, HttpUrl, SecretStr, field_validator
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

    # The LLM we send masked messages to. Any provider that accepts OpenAI's message
    # format works. The address is the part before "/chat/completions".
    llm_base_url: HttpUrl
    llm_api_key: SecretStr = Field(min_length=1)
    llm_model: str = Field(min_length=1)
    # The longest reply we ask for, in tokens (pieces of words). None means no limit.
    llm_max_tokens: int | None = Field(default=None, ge=1)

    # Our Postgres database. compose.yaml starts it, and sets the same password and port.
    postgres_password: SecretStr = Field(min_length=16)
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5435
    postgres_user: str = "shield"
    postgres_database: str = "shield"
    # Must be true if the database is reached over the internet.
    postgres_encrypted: bool = False

    @field_validator("llm_base_url")
    @classmethod
    def must_be_encrypted(cls, url):
        """Refuses http://, which anyone on the way can read. On this computer it's fine."""
        if url.scheme != "https" and url.host not in ("localhost", "127.0.0.1"):
            raise ValueError("LLM_BASE_URL must start with https://")
        return url
