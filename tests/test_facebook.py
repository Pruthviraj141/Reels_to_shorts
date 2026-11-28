from unittest.mock import MagicMock, patch
from app.routes.auth_facebook import serializer, FB_STATE_COOKIE_NAME

def test_facebook_login_redirect(client):
    response = client.get("/auth/facebook/login", follow_redirects=False)
    assert response.status_code == 302
    assert "facebook.com" in response.headers["location"]
    assert FB_STATE_COOKIE_NAME in response.cookies

def test_facebook_callback_state_mismatch(client):
    response = client.get(
        "/auth/facebook/callback?code=mock_code&state=bad_state",
        cookies={FB_STATE_COOKIE_NAME: serializer.dumps({"state": "valid_state"})}
    )
    assert response.status_code == 400
    assert "State verification mismatch" in response.json()["detail"]

def test_facebook_callback_success(client):
    state = "valid_fb_state"
    signed_state = serializer.dumps({
        "state": state,
        "redirect_uri": "http://localhost:8000/auth/facebook/callback"
    })

    with patch("httpx.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client_cls.return_value.__enter__.return_value = mock_client

        # Mock short token exchange
        mock_res_short = MagicMock(status_code=200)
        mock_res_short.json.return_value = {"access_token": "short_user_token"}

        # Mock long token exchange
        mock_res_long = MagicMock(status_code=200)
        mock_res_long.json.return_value = {"access_token": "long_user_token"}

        # Mock accounts fetch (Page)
        mock_res_accounts = MagicMock(status_code=200)
        mock_res_accounts.json.return_value = {
            "data": [{
                "id": "1234567890",
                "name": "My Viral Reels Page",
                "access_token": "page_long_token"
            }]
        }

        mock_client.get.side_effect = [mock_res_short, mock_res_long, mock_res_accounts]

        client.cookies.set(FB_STATE_COOKIE_NAME, signed_state)
        response = client.get(
            f"/auth/facebook/callback?code=valid_code&state={state}",
            follow_redirects=False
        )

        assert response.status_code == 302
        assert response.headers["location"] == "/"

