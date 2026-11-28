import json
import logging
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import ConnectedAccount
from app.services.crypto_service import decrypt_token, encrypt_token

logger = logging.getLogger(__name__)

os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"
os.environ["OAUTHLIB_RELAX_TOKEN_SCOPE"] = "1"

router = APIRouter(prefix="/auth/youtube", tags=["auth_youtube"])

serializer = URLSafeTimedSerializer(settings.SESSION_SECRET_KEY)
YT_STATE_COOKIE_NAME = "youtube_oauth_state"

YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile"
]

def get_flow(state: str | None = None, redirect_uri: str | None = None) -> Flow:
    """Builds the OAuth flow from client_secrets.json or client config."""
    secrets_path = Path(settings.YOUTUBE_CLIENT_SECRETS_FILE)
    if not secrets_path.is_absolute():
        secrets_path = Path(__file__).resolve().parent.parent.parent / secrets_path

    if not secrets_path.exists():
        raise HTTPException(
            status_code=400,
            detail=(
                f"YouTube OAuth client secrets file not found at: {secrets_path}. "
                "Please download your client_secrets.json from Google Cloud Console and place it in the project root."
            )
        )

    # Note: Allows HTTP only for localhost OAuth callback in testing
    os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"
    os.environ["OAUTHLIB_RELAX_TOKEN_SCOPE"] = "1"

    flow = Flow.from_client_secrets_file(
        str(secrets_path),
        scopes=YOUTUBE_SCOPES,
        state=state
    )
    flow.redirect_uri = redirect_uri or settings.YOUTUBE_REDIRECT_URI
    return flow

@router.get("/login")
def youtube_login(request: Request):
    """Starts Google OAuth 2.0 flow for YouTube."""
    state = secrets.token_urlsafe(32)

    # Determine redirect URI based on how the user accessed the server (localhost vs 127.0.0.1)
    host = request.headers.get("host", "")
    if "localhost" in host:
        redirect_uri = "http://localhost:8000/auth/youtube/callback"
    else:
        redirect_uri = settings.YOUTUBE_REDIRECT_URI

    flow = get_flow(state=state, redirect_uri=redirect_uri)
    authorization_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent"
    )

    signed_state = serializer.dumps({
        "state": state,
        "code_verifier": getattr(flow, "code_verifier", None),
        "redirect_uri": redirect_uri
    })

    response = RedirectResponse(url=authorization_url, status_code=302)
    response.set_cookie(
        key=YT_STATE_COOKIE_NAME,
        value=signed_state,
        httponly=True,
        max_age=900,
        samesite="lax",
        secure=redirect_uri.startswith("https")
    )
    return response

@router.get("/callback")
def youtube_callback(request: Request, db: Session = Depends(get_db)):
    """Handles Google OAuth 2.0 callback and extracts channel details."""
    error = request.query_params.get("error")
    if error:
        raise HTTPException(status_code=400, detail=f"Google authorization error: {error}")

    code = request.query_params.get("code")
    returned_state = request.query_params.get("state")
    if not code or not returned_state:
        raise HTTPException(status_code=400, detail="Missing authorization code or state parameter.")

    cookie_val = request.cookies.get(YT_STATE_COOKIE_NAME)
    if not cookie_val:
        raise HTTPException(status_code=400, detail="OAuth state cookie missing or expired. Please retry.")

    try:
        data = serializer.loads(cookie_val, max_age=900)
    except (BadSignature, SignatureExpired):
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state.")

    expected_state = data.get("state")
    if not expected_state or not secrets.compare_digest(expected_state, returned_state):
        raise HTTPException(status_code=400, detail="State verification mismatch.")

    redirect_uri = data.get("redirect_uri") or settings.YOUTUBE_REDIRECT_URI

    # Exchange code for credentials
    flow = get_flow(state=returned_state, redirect_uri=redirect_uri)
    if "code_verifier" in data and data["code_verifier"]:
        flow.code_verifier = data["code_verifier"]

    try:
        full_url = str(request.url)
        flow.fetch_token(authorization_response=full_url)
        credentials = flow.credentials
    except Exception as e:
        logger.error(f"Failed to fetch YouTube token: {e}")
        raise HTTPException(status_code=400, detail=f"Google token exchange failed: {str(e)}")

    # Discover YouTube channel name
    channel_title = "YouTube Channel"
    channel_id = "default"
    try:
        youtube = build("youtube", "v3", credentials=credentials)
        channels_response = youtube.channels().list(part="snippet", mine=True).execute()
        items = channels_response.get("items", [])
        if items:
            channel_title = items[0]["snippet"].get("title", "YouTube Channel")
            channel_id = items[0].get("id")
        else:
            try:
                userinfo_service = build("oauth2", "v2", credentials=credentials)
                user_info = userinfo_service.userinfo().get().execute()
                channel_title = user_info.get("name") or user_info.get("email") or "YouTube Channel"
                channel_id = user_info.get("id", "default")
            except Exception:
                pass
    except Exception as ce:
        logger.warning(f"Could not fetch channel details, defaulting: {ce}")

    # Persist or update account in database
    account = db.query(ConnectedAccount).filter_by(platform="youtube").first()
    enc_access = encrypt_token(credentials.token)
    enc_refresh = encrypt_token(credentials.refresh_token) if credentials.refresh_token else None

    if not account:
        account = ConnectedAccount(
            platform="youtube",
            platform_user_id=channel_id,
            username_or_channel_name=channel_title,
            encrypted_access_token=enc_access,
            encrypted_refresh_token=enc_refresh,
            token_expiry=credentials.expiry,
            connected_at=datetime.now(timezone.utc)
        )
        db.add(account)
    else:
        account.platform_user_id = channel_id
        account.username_or_channel_name = channel_title
        account.encrypted_access_token = enc_access
        if enc_refresh:
            account.encrypted_refresh_token = enc_refresh
        account.token_expiry = credentials.expiry
        account.connected_at = datetime.now(timezone.utc)

    db.commit()

    response = RedirectResponse(url="/", status_code=302)
    response.delete_cookie(YT_STATE_COOKIE_NAME)
    return response

@router.post("/disconnect")
def youtube_disconnect(db: Session = Depends(get_db)):
    """Disconnects the YouTube account from the database."""
    account = db.query(ConnectedAccount).filter_by(platform="youtube").first()
    if account:
        db.delete(account)
        db.commit()
    return RedirectResponse(url="/", status_code=302)

def get_youtube_credentials(db: Session) -> Credentials:
    """
    Constructs Google OAuth2 Credentials from encrypted database storage.
    Automatically refreshes if expired.
    """
    account = db.query(ConnectedAccount).filter_by(platform="youtube").first()
    if not account:
        raise ValueError("YouTube account is not connected.")

    access_token = decrypt_token(account.encrypted_access_token)
    refresh_token = decrypt_token(account.encrypted_refresh_token)

    secrets_path = Path(settings.YOUTUBE_CLIENT_SECRETS_FILE)
    if not secrets_path.is_absolute():
        secrets_path = Path(__file__).resolve().parent.parent.parent / secrets_path

    client_id = None
    client_secret = None
    token_uri = "https://oauth2.googleapis.com/token"

    if secrets_path.exists():
        with open(secrets_path, "r", encoding="utf-8") as f:
            secret_data = json.load(f)
            web_cfg = secret_data.get("web") or secret_data.get("installed", {})
            client_id = web_cfg.get("client_id")
            client_secret = web_cfg.get("client_secret")
            token_uri = web_cfg.get("token_uri", token_uri)

    creds = Credentials(
        token=access_token,
        refresh_token=refresh_token,
        token_uri=token_uri,
        client_id=client_id,
        client_secret=client_secret,
        scopes=YOUTUBE_SCOPES
    )

    if creds.expired and creds.refresh_token:
        import google.auth.transport.requests
        request = google.auth.transport.requests.Request()
        creds.refresh(request)

        # Update persisted tokens
        account.encrypted_access_token = encrypt_token(creds.token)
        account.token_expiry = creds.expiry
        db.commit()

    return creds
