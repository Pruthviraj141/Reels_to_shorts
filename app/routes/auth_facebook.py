import logging
import secrets
from datetime import datetime, timezone
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import ConnectedAccount
from app.services.crypto_service import encrypt_token

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth/facebook", tags=["auth_facebook"])

serializer = URLSafeTimedSerializer(settings.SESSION_SECRET_KEY)
FB_STATE_COOKIE_NAME = "facebook_oauth_state"

FB_SCOPES = [
    "pages_show_list",
    "pages_read_engagement",
    "pages_manage_posts"
]

GRAPH_API_VERSION = "v21.0"
FB_AUTH_URL = f"https://www.facebook.com/{GRAPH_API_VERSION}/dialog/oauth"
FB_TOKEN_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}/oauth/access_token"
FB_ACCOUNTS_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}/me/accounts"

@router.get("/login")
def facebook_login(request: Request):
    """Starts Facebook OAuth 2.0 flow to connect a Facebook Page."""
    if not settings.FACEBOOK_APP_ID or not settings.FACEBOOK_APP_SECRET:
        raise HTTPException(
            status_code=400,
            detail="FACEBOOK_APP_ID or FACEBOOK_APP_SECRET is not configured in .env."
        )

    # Meta requires literal 'localhost' for insecure HTTP in development. 127.0.0.1 is rejected by Meta.
    host = request.headers.get("host", "")
    if "127.0.0.1" in host:
        return RedirectResponse(url="http://localhost:8000/auth/facebook/login", status_code=302)

    state = secrets.token_urlsafe(32)
    redirect_uri = "http://localhost:8000/auth/facebook/callback"

    params = {
        "client_id": settings.FACEBOOK_APP_ID,
        "redirect_uri": redirect_uri,
        "state": state,
        "scope": ",".join(FB_SCOPES),
        "response_type": "code"
    }

    signed_state = serializer.dumps({
        "state": state,
        "redirect_uri": redirect_uri
    })

    auth_url = f"{FB_AUTH_URL}?{urlencode(params)}"
    response = RedirectResponse(url=auth_url, status_code=302)
    response.set_cookie(
        key=FB_STATE_COOKIE_NAME,
        value=signed_state,
        httponly=True,
        max_age=900,
        samesite="lax",
        secure=False
    )
    return response

@router.get("/callback")
def facebook_callback(request: Request, db: Session = Depends(get_db)):
    """Handles Facebook OAuth 2.0 callback, gets long-lived Page Token, and connects Page."""
    error = request.query_params.get("error")
    if error:
        err_desc = request.query_params.get("error_description", error)
        raise HTTPException(status_code=400, detail=f"Facebook authorization error: {err_desc}")

    code = request.query_params.get("code")
    returned_state = request.query_params.get("state")
    if not code or not returned_state:
        raise HTTPException(status_code=400, detail="Missing authorization code or state parameter.")

    cookie_val = request.cookies.get(FB_STATE_COOKIE_NAME)
    if not cookie_val:
        raise HTTPException(status_code=400, detail="OAuth state cookie missing or expired. Please retry.")

    try:
        data = serializer.loads(cookie_val, max_age=900)
    except (BadSignature, SignatureExpired):
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state.")

    expected_state = data.get("state")
    if not expected_state or not secrets.compare_digest(expected_state, returned_state):
        raise HTTPException(status_code=400, detail="State verification mismatch.")

    redirect_uri = data.get("redirect_uri") or settings.FACEBOOK_REDIRECT_URI

    # Exchange code for short-lived user access token
    with httpx.Client(timeout=30.0) as client:
        token_params = {
            "client_id": settings.FACEBOOK_APP_ID,
            "redirect_uri": redirect_uri,
            "client_secret": settings.FACEBOOK_APP_SECRET,
            "code": code
        }
        res = client.get(FB_TOKEN_URL, params=token_params)
        token_data = res.json()
        if res.status_code != 200 or "access_token" not in token_data:
            err = token_data.get("error", {}).get("message", res.text)
            logger.error(f"Failed to exchange Facebook token: {err}")
            raise HTTPException(status_code=400, detail=f"Facebook token exchange failed: {err}")

        short_user_token = token_data["access_token"]

        # Exchange for long-lived user access token (valid 60 days)
        exchange_params = {
            "grant_type": "fb_exchange_token",
            "client_id": settings.FACEBOOK_APP_ID,
            "client_secret": settings.FACEBOOK_APP_SECRET,
            "fb_exchange_token": short_user_token
        }
        long_res = client.get(FB_TOKEN_URL, params=exchange_params)
        long_data = long_res.json()
        user_access_token = long_data.get("access_token", short_user_token)

        # Retrieve user's Facebook Pages
        accounts_res = client.get(FB_ACCOUNTS_URL, params={"access_token": user_access_token})
        accounts_data = accounts_res.json()
        pages = accounts_data.get("data", [])

        if not pages:
            raise HTTPException(
                status_code=400,
                detail="No Facebook Pages found under this Facebook account. Please create a Facebook Page first at facebook.com/pages/create."
            )

        # Select first Page
        selected_page = pages[0]
        page_id = selected_page["id"]
        page_name = selected_page.get("name", "Facebook Page")
        page_access_token = selected_page["access_token"]

    # Persist in database
    account = db.query(ConnectedAccount).filter_by(platform="facebook").first()
    enc_token = encrypt_token(page_access_token)

    if not account:
        account = ConnectedAccount(
            platform="facebook",
            platform_user_id=page_id,
            username_or_channel_name=page_name,
            encrypted_access_token=enc_token,
            connected_at=datetime.now(timezone.utc)
        )
        db.add(account)
    else:
        account.platform_user_id = page_id
        account.username_or_channel_name = page_name
        account.encrypted_access_token = enc_token
        account.connected_at = datetime.now(timezone.utc)

    db.commit()

    response = RedirectResponse(url="/", status_code=302)
    response.delete_cookie(FB_STATE_COOKIE_NAME)
    return response

@router.post("/disconnect")
def facebook_disconnect(db: Session = Depends(get_db)):
    """Disconnects the Facebook account from the database."""
    account = db.query(ConnectedAccount).filter_by(platform="facebook").first()
    if account:
        db.delete(account)
        db.commit()
    return RedirectResponse(url="/", status_code=302)

