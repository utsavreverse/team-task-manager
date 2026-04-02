from datetime import datetime, timezone
import json
import redis
import subprocess
import time

from src.core.config import get_settings

settings = get_settings()


def run_health_tests() -> dict:
    """
    This function defines the health of the API,
    it runs selective tests of all the endpoints to ensure that the API is working
    as expected. It moniters the running time of the tests and returns the status
    of the tests along with the duration and timestap.
    """

    # Record the start time to calculate the duration of the tests
    start = time.time()

    # Run only tests marked with `@pytest.mark.healthcheck`
    result = subprocess.run(
        ["pytest", "-m", "healthcheck", "tests/api"],
        capture_output=True,
        text=True,
    )

    # Calculate the duration of the tests
    duration = time.time() - start

    # Determine the status of the tests based on the return code
    status = "pass" if result.returncode == 0 else "fail"

    # Create and return the payload with the status, timestamp of the test run, and duration of the tests
    payload = {
        "status": status,
        "last_run_at": datetime.now(timezone.utc).isoformat(),
        "duration_seconds": round(duration, 2),
    }
    return payload, result.returncode


def main() -> int:
    """
    This function runs the health tests and stores the results in Redis.
    It returns the status code of the test run, which can be used to determine
    if the API is healthy or not.
    """

    # Run the health tests and get the payload and status code
    payload, code = run_health_tests()

    # Store the health test results in Redis under a specific key for later retrieval by the health check endpoint
    client = redis.from_url(str(settings.REDIS_URL))
    client.set(str(settings.REDIS_KEY_HEALTH), json.dumps(payload))

    return code


if __name__ == "__main__":
    # Run the main function and exit with the returned status code to indicate success or failure of the health tests
    raise SystemExit(main())
