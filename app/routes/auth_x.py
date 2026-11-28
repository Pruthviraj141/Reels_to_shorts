import base64
import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import ConnectedAccount
from app.services.crypto_service import decrypt_token, encrypt_token

router = APIRouter(prefix="/auth/x", tags=["auth_x"])

serializer = URLSafeTimedSerializer(settings.SESSION_SECRET_KEY)
STATE_COOKIE_NAME = "x_oauth_state"

X_SCOPES = [
    "tweet.read",
    "tweet.write",
    "users.read",
    "media.write",
    "offline.access"
]

def generate_pkce_pair():
    """Generates code_verifier and S256 code_challenge for OAuth 2.0 PKCE."""
    code_verifier = secrets.token_urlsafe(64)
    hashed = hashlib.sha256(code_verifier.encode("ascii")).digest()
    code_challenge = base64.urlsafe_b64encode(hashed).decode("ascii").rstrip("=")
    return code_verifier, code_challenge

@router.get("/login")
def x_login():
    """Starts the OAuth 2.0 PKCE flow for X (Twitter)."""
    if not settings.X_CLIENT_ID:
        raise HTTPException(status_code=400, detail="X_CLIENT_ID is not configured in .env")

    state = secrets.token_urlsafe(32)
    code_verifier, code_challenge = generate_pkce_pair()

    # Package state and verifier in a signed, tamper-proof cookie payload
    payload = {"state": state, "code_verifier": code_verifier}
    signed_token = serializer.dumps(payload)

    params = {
        "response_type": "code",
        "client_id": settings.X_CLIENT_ID,
        "redirect_uri": settings.X_REDIRECT_URI,
        "scope": " ".join(X_SCOPES),
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256"
    }
    auth_url = f"https://twitter.com/i/oauth2/authorize?{urlencode(params)}"

    response = RedirectResponse(url=auth_url, status_code=302)
    # Store in HTTP-only cookie with 15 min TTL
    response.set_cookie(
        key=STATE_COOKIE_NAME,
        value=signed_token,
        httponly=True,
        max_age=900,
        samesite="lax",
        secure=settings.X_REDIRECT_URI.startswith("https")
    )
    return response

@router.get("/callback")
async def x_callback(request: Request, db: Session = Depends(get_db)):
    """Handles OAuth 2.0 callback, verifies PKCE, and fetches user account info."""
    error = request.query_params.get("error")
    if error:
        error_desc = request.query_params.get("error_description", error)
        raise HTTPException(status_code=400, detail=f"X authorization error: {error_desc}")

    code = request.query_params.get("code")
    returned_state = request.query_params.get("state")
    if not code or not returned_state:
        raise HTTPException(status_code=400, detail="Missing authorization code or state parameter.")

    cookie_val = request.cookies.get(STATE_COOKIE_NAME)
    if not cookie_val:
        raise HTTPException(status_code=400, detail="Session expired or state cookie missing. Please retry.")

    try:
        data = serializer.loads(cookie_val, max_age=900)
    except (BadSignature, SignatureExpired):
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state signature.")

    expected_state = data.get("state")
    code_verifier = data.get("code_verifier")

    if not expected_state or not secrets.compare_digest(expected_state, returned_state):
        raise HTTPException(status_code=400, detail="State mismatch. Possible CSRF attack detected.")

    # Exchange code for token
    token_url = "https://api.x.com/2/oauth2/token"
    token_data = {
        "code": code,
        "grant_type": "authorization_code",
        "client_id": settings.X_CLIENT_ID,
        "redirect_uri": settings.X_REDIRECT_URI,
        "code_verifier": code_verifier
    }

    auth_header = None
    if settings.X_CLIENT_SECRET:
        creds = f"{settings.X_CLIENT_ID}:{settings.X_CLIENT_SECRET}"
        basic = base64.b64encode(creds.encode("utf-8")).decode("utf-8")
        auth_header = {"Authorization": f"Basic {basic}"}

    async with httpx.AsyncClient(timeout=30.0) as client:
        token_res = await client.post(token_url, data=token_data, headers=auth_header)
        if token_res.status_code != 200:
            raise HTTPException(
                status_code=400,
                detail=f"Failed to retrieve access token from X: {token_res.text}"
            )

        token_json = token_res.json()
        access_token = token_json.get("access_token")
        refresh_token = token_json.get("refresh_token")
        expires_in = token_json.get("expires_in", 7200)

        # Verify account: GET /2/users/me
        user_res = await client.get(
            "https://api.x.com/2/users/me",
            headers={"Authorization": f"Bearer {access_token}"}
        )
        if user_res.status_code != 200:
            raise HTTPException(
                status_code=400,
                detail=f"Failed to fetch X user profile: {user_res.text}"
            )

        user_data = user_res.json().get("data", {})
        user_id = user_data.get("id")
        username = user_data.get("username", "x_user")

    # Persist or update account in database with encrypted tokens
    expiry_time = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
    account = db.query(ConnectedAccount).filter_by(platform="x").first()
    if not account:
        account = ConnectedAccount(
            platform="x",
            platform_user_id=user_id,
            username_or_channel_name=username,
            encrypted_access_token=encrypt_token(access_token),
            encrypted_refresh_token=encrypt_token(refresh_token),
            token_expiry=expiry_time,
            connected_at=datetime.now(timezone.utc)
        )
        db.add(account)
    else:
        account.platform_user_id = user_id
        account.username_or_channel_name = username
        account.encrypted_access_token = encrypt_token(access_token)
        account.encrypted_refresh_token = encrypt_token(refresh_token)
        account.token_expiry = expiry_time
        account.connected_at = datetime.now(timezone.utc)

    db.commit()

    response = RedirectResponse(url="/", status_code=302)
    response.delete_cookie(STATE_COOKIE_NAME)
    return response

@router.post("/disconnect")
def x_disconnect(db: Session = Depends(get_db)):
    """Disconnects the X account from the database."""
    account = db.query(ConnectedAccount).filter_by(platform="x").first()
    if account:
        db.delete(account)
        db.commit()
    return RedirectResponse(url="/", status_code=302)

async def get_valid_x_access_token(db: Session) -> str:
    """
    Retrieves the decrypted valid access token for X.
    Refreshes the token automatically if near expiration.
    """
    account = db.query(ConnectedAccount).filter_by(platform="x").first()
    if not account:
        raise ValueError("X account is not connected.")

    current_token = decrypt_token(account.encrypted_access_token)
    refresh_token = decrypt_token(account.encrypted_refresh_token)
    expiry = account.token_expiry

    if not current_token:
        raise ValueError("Decryption of X access token failed.")

    # Refresh if within 5 minutes of expiring
    is_expired = False
    if expiry:
        # Normalize timezone
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) >= expiry - timedelta(minutes=5):
            is_expired = True

    if is_expired and refresh_token:
        token_url = "https://api.x.com/2/oauth2/token"
        data = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": settings.X_CLIENT_ID
        }
        headers = None
        if settings.X_CLIENT_SECRET:
            creds = f"{settings.X_CLIENT_ID}:{settings.X_CLIENT_SECRET}"
            basic = base64.b64encode(creds.encode("utf-8")).decode("utf-8")
            headers = {"Authorization": f"Basic {basic}"}

        async with httpx.AsyncClient(timeout=30.0) as client:
            res = await client.post(token_url, data=data, headers=headers)
            if res.status_code == 200:
                body = res.json()
                new_access = body.get("access_token")
                new_refresh = body.get("refresh_token", refresh_token)
                expires_in = body.get("expires_in", 7200)

                account.encrypted_access_token = encrypt_token(new_access)
                account.encrypted_refresh_token = encrypt_token(new_refresh)
                account.token_expiry = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
                db.commit()
                return new_access

    return current_token
