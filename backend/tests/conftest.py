import pytest
from django.core.cache import cache

# Tests create hundreds of users; the real hasher (PBKDF2, slow on purpose) made that the biggest cost of a run.
# MD5 is fine here only because test passwords protect nothing. Production settings are untouched.
FAST_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture(autouse=True)
def fast_password_hasher(request, settings):
    """A test marked real_password_hasher checks the production hashing itself, so it keeps the real one."""
    if "real_password_hasher" not in request.keywords:
        settings.PASSWORD_HASHERS = FAST_HASHERS


@pytest.fixture(autouse=True)
def reset_throttle_counters():
    """Throttle counters live in the cache; without this, requests from earlier tests would count against later ones."""
    cache.clear()
    yield
    cache.clear()
