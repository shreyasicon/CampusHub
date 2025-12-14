import pytest

@pytest.fixture(autouse=True, scope="function")
def reset_counters():
    # Reset COUNTERS before and after each test
    try:
        from app_main import COUNTERS
    except ImportError:
        yield
        return
    COUNTERS["micro"] = 1
    COUNTERS["borrow"] = 1
    COUNTERS["market"] = 1
    yield
    COUNTERS["micro"] = 1
    COUNTERS["borrow"] = 1
    COUNTERS["market"] = 1