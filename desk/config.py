"""Settings read from .env. A missing value stops the app with one clear sentence."""

import os

from dotenv import load_dotenv

load_dotenv()  # reads the .env file in the project root, if present


class SettingMissing(RuntimeError):
    """A required setting is absent. The message is safe to show to a person."""


def require(name: str) -> str:
    """Return the value of a required environment variable, or raise SettingMissing."""
    value = os.environ.get(name, "").strip()
    if not value:
        raise SettingMissing(
            f"{name} is missing. Add it to .env (see .env.example) and try again."
        )
    return value
