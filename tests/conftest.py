"""Test rules. Tests run only on the dev branch, never on production.

If TEST_DATABASE_URL is set, every test and tool uses it as DATABASE_URL.
If the two URLs are the same, the test run stops before it touches anything.
"""

import os

from dotenv import load_dotenv

load_dotenv()  # so the values from .env are visible before pytest starts


def pytest_configure(config):
    test_url = os.environ.get("TEST_DATABASE_URL", "").strip()
    production_url = os.environ.get("DATABASE_URL", "").strip()
    if not test_url:
        return
    if test_url == production_url:
        import pytest

        pytest.exit(
            "TEST_DATABASE_URL points at the same database as DATABASE_URL. "
            "Point it at the dev branch and try again.",
            returncode=2,
        )
    os.environ["DATABASE_URL"] = test_url
