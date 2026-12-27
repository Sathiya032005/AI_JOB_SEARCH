import pytest

from jobagent.api.auth import reset_limiters


@pytest.fixture(autouse=True)
def _fresh_rate_limits():
    reset_limiters()
    yield
    reset_limiters()
