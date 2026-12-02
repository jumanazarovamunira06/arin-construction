import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def reset_throttle_counters():
    """Throttle counters live in the cache; without this, requests from earlier tests would count against later ones."""
    cache.clear()
    yield
    cache.clear()
