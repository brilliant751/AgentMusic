from pathlib import Path
import sys

from fastapi import HTTPException
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.main import app


client = TestClient(app)


def test_404_error_envelope_contains_request_id() -> None:
    response = client.get("/missing")

    assert response.status_code == 404
    payload = response.json()
    assert payload["error"]["code"] == "HTTP_ERROR"
    assert payload["error"]["message"]
    assert payload["error"]["requestId"]


def test_health_has_x_request_id_header() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.headers.get("X-Request-Id")


@app.get("/_test/http-exception-with-headers")
def _test_http_exception_with_headers() -> None:
    raise HTTPException(status_code=401, detail="Unauthorized", headers={"WWW-Authenticate": "Bearer"})


def test_http_exception_preserves_headers() -> None:
    response = client.get("/_test/http-exception-with-headers")

    assert response.status_code == 401
    assert response.headers.get("WWW-Authenticate") == "Bearer"
