from unittest.mock import MagicMock, patch
from app.routes.auth_youtube import serializer, YT_STATE_COOKIE_NAME

def test_youtube_login_sets_cookie_and_redirects(client):
    response = client.get("/auth/youtube/login", follow_redirects=False)
    assert response.status_code == 302
    assert "accounts.google.com" in response.headers["location"]
    assert YT_STATE_COOKIE_NAME in response.cookies

def test_youtube_callback_handles_mismatch_state(client):
    response = client.get(
        "/auth/youtube/callback?code=mock_code&state=invalid_state",
        cookies={YT_STATE_COOKIE_NAME: serializer.dumps({"state": "expected_state"})}
    )
    assert response.status_code == 400
    assert "State verification mismatch" in response.json()["detail"]

def test_youtube_callback_successful(client):
    mock_creds = MagicMock()
    mock_creds.token = "mock_access_token"
    mock_creds.refresh_token = "mock_refresh_token"
    mock_creds.expiry = None

    state = "test_valid_state"
    signed_state = serializer.dumps({
        "state": state,
        "code_verifier": "mock_verifier",
        "redirect_uri": "http://127.0.0.1:8000/auth/youtube/callback"
    })

    with patch("app.routes.auth_youtube.get_flow") as mock_flow_fn, \
         patch("app.routes.auth_youtube.build") as mock_build_fn:
        
        mock_flow = MagicMock()
        mock_flow.credentials = mock_creds
        mock_flow_fn.return_value = mock_flow

        mock_yt = MagicMock()
        mock_yt.channels().list().execute.return_value = {
            "items": [{"id": "UC12345", "snippet": {"title": "Test Channel"}}]
        }
        mock_build_fn.return_value = mock_yt

        client.cookies.set(YT_STATE_COOKIE_NAME, signed_state)
        response = client.get(
            f"/auth/youtube/callback?code=mock_code&state={state}",
            follow_redirects=False
        )

        assert response.status_code == 302
        assert response.headers["location"] == "/"

