"""Smoke tests: the Django project is configured and talks to PostgreSQL."""
import pytest
from django.db import connection


@pytest.mark.django_db
def test_database_is_postgresql():
    assert connection.vendor == "postgresql"


@pytest.mark.django_db
def test_tests_run_in_separate_test_database():
    # pytest-django must never touch the real "arin" database.
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database()")
        assert cursor.fetchone()[0] == "test_arin"
