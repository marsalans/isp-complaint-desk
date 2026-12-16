"""Shared test rules. Tests run only on the dev branch, never on production."""

import os

import pytest


@pytest.fixture(autouse=True, scope="session")
def refuse_production_database():
    test_url = os.environ.get("TEST_DATABASE_URL", "").strip()
    production_url = os.environ.get("DATABASE_URL", "").strip()
    if test_url and test_url == production_url:
        pytest.exit(
            "TEST_DATABASE_URL points at the same database as DATABASE_URL. "
            "Point it at the dev branch and try again.",
            returncode=2,
        )
