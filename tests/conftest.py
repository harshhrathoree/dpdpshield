"""pytest runs this file before any test."""

import os

# Use a fake key, so tests work on any computer and never touch the real one.
# Environment variables win over the .env file.
os.environ["SHIELD_API_KEY"] = "fake-key-for-tests-only-0123456789"
# example.com is reserved for examples, so a test can never reach a real LLM.
os.environ["LLM_BASE_URL"] = "https://llm.example.com/v1"
os.environ["LLM_API_KEY"] = "fake-llm-key"
os.environ["LLM_MODEL"] = "fake-model"
# The test database in compose.yaml, never the real one.
os.environ["POSTGRES_PASSWORD"] = "fake-password-for-tests"
os.environ["POSTGRES_HOST"] = "localhost"
os.environ["POSTGRES_PORT"] = "5436"
