"""
Test settings - uses SQLite for fast, isolated tests.
"""
from .settings import *  # noqa: F403,F401

# Override database for tests
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

# Enable migrations for tests to create tables
# MIGRATION_MODULES = DisableMigrations()  # Disabled for now

# Use faster password hasher for tests
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

# Disable channel layer for tests that don't need it
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer",
    }
}