from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from app.api.main import app
from app.api.schemas import MatchRequest, NarrationRequest, PlayerProfileRequest
from app.data.statsbomb_client import get_raw_match_data

client = TestClient(app)


def test_health_endpoint_does_not_require_statsbombpy_or_model_download():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.parametrize("bad_id", [0, -1, True, 1.5, "123"])
def test_match_request_rejects_non_positive_or_non_integer_ids(bad_id):
    with pytest.raises(ValidationError):
        MatchRequest(match_id=bad_id)


def test_profile_request_requires_player_name():
    with pytest.raises(ValidationError):
        PlayerProfileRequest(match_id=123)


def test_narration_request_restricts_style():
    with pytest.raises(ValidationError):
        NarrationRequest(match_id=123, style="improvisado")


@pytest.mark.parametrize("bad_id", [0, -1, True, "abc", 1.5])
def test_raw_data_function_rejects_invalid_ids_before_network_call(bad_id):
    with pytest.raises(ValueError):
        get_raw_match_data(bad_id)


def test_openapi_exposes_api_and_agent_endpoints():
    paths = client.get("/openapi.json").json()["paths"]
    assert "/match_summary" in paths
    assert "/player_profile" in paths
    assert "/player_compare" in paths
    assert "/ask_match" in paths
    assert "/narration" in paths
