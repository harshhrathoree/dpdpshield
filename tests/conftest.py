"""pytest runs this file before any test."""

import os

# Use a fake key, so tests work on any computer and never touch the real one.
# Environment variables win over the .env file.
os.environ["SHIELD_API_KEY"] = "fake-key-for-tests-only-0123456789"
