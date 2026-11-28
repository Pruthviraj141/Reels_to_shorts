import sys
import os
import requests
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings
from app.database import SessionLocal, init_db
from app.models import ConnectedAccount
from app.services.crypto_service import encrypt_token

def exchange_and_save_token(input_token: str):
    app_id = settings.FACEBOOK_APP_ID
    app_secret = settings.FACEBOOK_APP_SECRET
    page_id = settings.FACEBOOK_PAGE_ID

    print(f"Exchanging token for App ID {app_id} and Page ID {page_id}...")

    # Step 1: Exchange input token for 60-day Long-Lived User Token
    u1 = "https://graph.facebook.com/v21.0/oauth/access_token"
    p1 = {
        "grant_type": "fb_exchange_token",
        "client_id": app_id,
        "client_secret": app_secret,
        "fb_exchange_token": input_token.strip()
    }
    r1 = requests.get(u1, params=p1).json()
    if "access_token" not in r1:
        # If it's already a page token or exchange failed, check debug
        print("Note: Step 1 exchange response:", r1)
        long_lived_token = input_token.strip()
    else:
        long_lived_token = r1["access_token"]
        print("Obtained Long-Lived User Access Token.")

    # Step 2: Fetch Page Access Token using the long-lived token
    u2 = f"https://graph.facebook.com/v21.0/{page_id}"
    p2 = {
        "fields": "access_token,name",
        "access_token": long_lived_token
    }
    r2 = requests.get(u2, params=p2).json()
    if "access_token" in r2:
        final_token = r2["access_token"]
        page_name = r2.get("name", "Youknow")
        print(f"Obtained Permanent Page Access Token for '{page_name}'.")
    else:
        print("Could not fetch page token directly, verifying input token:", r2)
        final_token = input_token.strip()
        page_name = "Youknow"

    # Step 3: Debug the final token
    u3 = "https://graph.facebook.com/debug_token"
    p3 = {
        "input_token": final_token,
        "access_token": f"{app_id}|{app_secret}"
    }
    r3 = requests.get(u3, params=p3).json()
    data = r3.get("data", {})
    is_valid = data.get("is_valid", False)
    expires_at = data.get("expires_at", 0)
    expiry_desc = "Never" if expires_at == 0 else f"in {expires_at} timestamp"

    print(f"Token Debug: Valid={is_valid}, Type={data.get('type')}, Expiry={expiry_desc}")

    if not is_valid:
        print("ERROR: Token is invalid according to Meta Debug API.")
        return False

    # Step 4: Update .env file
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if env_path.exists():
        content = env_path.read_text(encoding="utf-8")
        lines = []
        found = False
        for line in content.splitlines():
            if line.startswith("FACEBOOK_PAGE_ACCESS_TOKEN="):
                lines.append(f"FACEBOOK_PAGE_ACCESS_TOKEN={final_token}")
                found = True
            else:
                lines.append(line)
        if not found:
            lines.append(f"FACEBOOK_PAGE_ACCESS_TOKEN={final_token}")
        env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("Updated FACEBOOK_PAGE_ACCESS_TOKEN in .env")

    # Step 5: Update SQLite ConnectedAccount
    init_db()
    db = SessionLocal()
    try:
        acc = db.query(ConnectedAccount).filter_by(platform="facebook").first()
        if not acc:
            acc = ConnectedAccount(platform="facebook", platform_user_id=page_id)
            db.add(acc)
        acc.username_or_channel_name = page_name
        acc.encrypted_access_token = encrypt_token(final_token)
        db.commit()
        print("Updated ConnectedAccount in database.")
    finally:
        db.close()

    print(f"SUCCESS: Permanent Page Access Token configured for '{page_name}'!")
    return True

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python scripts/update_facebook_token.py <ACCESS_TOKEN>")
        sys.exit(1)
    exchange_and_save_token(sys.argv[1])

