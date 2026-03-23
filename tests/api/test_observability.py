from fastapi.testclient import TestClient
from src.main import app


# Add temporary test routes to the app instance specifically for this test
@app.get("/ping")
async def ping():
    return {"status": "ok"}


@app.get("/error")
async def error():
    raise ValueError("This is a test error that should be caught and hidden")


client = TestClient(app, raise_server_exceptions=False)


def test_request_id_in_headers():
    """Test that the X-Request-ID header is included in responses for observability."""

    response = client.get("/ping")
    assert response.status_code == 200
    assert "X-Request-ID" in response.headers
    assert len(response.headers["X-Request-ID"]) > 0


def test_global_exception_handler_hides_internals():
    """Test that the global exception handler catches errors and does not expose internals."""
    
    response = client.get("/error")
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal Server Error"}
    assert "Test error" not in response.text
