from datetime import datetime, timezone
import json
import redis
import subprocess
import time

from src.core.config import get_settings

settings = get_settings()

def run_health_tests() -> dict:
    start = time.time()
    
    # Run only tests marked with `@pytest.mark.healthcheck`
    result = subprocess.run(
        ["pytest", "-m", "healthcheck", "tests/api"],
        capture_output=True,
        text=True,
    )
    duration = time.time() - start
    status = "pass" if result.returncode == 0 else "fail"
    payload = {
        "status": status,
        "last_run_at": datetime.now(timezone.utc).isoformat(),
        "duration_seconds": round(duration, 2),
    }
    return payload, result.returncode

def main() -> int:
    payload, code = run_health_tests()
    client = redis.from_url(str(settings.REDIS_URL))
    client.set(str(settings.REDIS_KEY_HEALTH), json.dumps(payload))
    return code

if __name__ == "__main__":
    raise SystemExit(main())