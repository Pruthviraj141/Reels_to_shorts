import logging
import os
from pathlib import Path
import httpx
from sqlalchemy.orm import Session

from app.models import ConnectedAccount
from app.services.crypto_service import decrypt_token

logger = logging.getLogger(__name__)

GRAPH_API_VERSION = "v21.0"
BASE_GRAPH_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}"

class FacebookPublishError(Exception):
    def __init__(self, message: str, is_quota_error: bool = False):
        super().__init__(message)
        self.is_quota_error = is_quota_error

def get_facebook_page_credentials(db: Session) -> tuple[str, str]:
    """
    Retrieves the connected Facebook Page ID and decrypted Page Access Token.
    Supports either database-persisted OAuth or direct .env configuration.
    """
    from app.config import settings
    if settings.FACEBOOK_PAGE_ID and settings.FACEBOOK_PAGE_ACCESS_TOKEN:
        return settings.FACEBOOK_PAGE_ID.strip(), settings.FACEBOOK_PAGE_ACCESS_TOKEN.strip()

    account = db.query(ConnectedAccount).filter_by(platform="facebook").first()
    if not account or not account.encrypted_access_token or not account.platform_user_id:
        raise FacebookPublishError("Facebook Page is not connected.")

    page_id = account.platform_user_id
    page_access_token = decrypt_token(account.encrypted_access_token)
    return page_id, page_access_token

def upload_to_facebook_reels(
    video_path: Path,
    caption: str,
    db: Session
) -> dict:
    """
    Uploads a normalized vertical video to Facebook Page as a native Reel
    using Meta Graph API v21.0 (upload_phase=start -> upload binary -> upload_phase=finish).
    """
    page_id, page_access_token = get_facebook_page_credentials(db)

    if not video_path.exists():
        raise FacebookPublishError(f"Video file not found at {video_path}")

    file_size = os.path.getsize(video_path)

    with httpx.Client(timeout=120.0) as client:
        # Phase 1: Initialize upload
        init_url = f"{BASE_GRAPH_URL}/{page_id}/video_reels"
        init_payload = {
            "upload_phase": "start",
            "access_token": page_access_token
        }
        try:
            init_res = client.post(init_url, data=init_payload)
            init_data = init_res.json()
        except Exception as e:
            logger.error(f"Failed to initiate Facebook Reel upload: {e}")
            raise FacebookPublishError(f"Facebook Reel init request failed: {e}")

        if init_res.status_code != 200 or "video_id" not in init_data or "upload_url" not in init_data:
            err_msg = init_data.get("error", {}).get("message", init_res.text)
            err_code = init_data.get("error", {}).get("code", 0)
            # Meta error codes for rate limiting/quota: 4, 17, 32, 613
            is_quota = err_code in (4, 17, 32, 613) or "limit reached" in str(err_msg).lower()
            logger.error(f"Facebook Reel init failed ({init_res.status_code}): {err_msg}")
            raise FacebookPublishError(f"Facebook Reel init failed: {err_msg}", is_quota_error=is_quota)

        video_id = init_data["video_id"]
        upload_url = init_data["upload_url"]

        # Phase 2: Upload video binary
        try:
            with open(video_path, "rb") as f:
                video_bytes = f.read()

            upload_headers = {
                "Authorization": f"OAuth {page_access_token}",
                "offset": "0",
                "file_size": str(file_size)
            }
            upload_res = client.post(upload_url, headers=upload_headers, content=video_bytes)
            upload_data = upload_res.json() if upload_res.headers.get("content-type", "").startswith("application/json") else {}
        except Exception as e:
            logger.error(f"Failed to transfer video bytes to Facebook: {e}")
            raise FacebookPublishError(f"Facebook Reel binary transfer failed: {e}")

        if upload_res.status_code not in (200, 201) or (upload_data and not upload_data.get("success", True)):
            err_msg = upload_data.get("error", {}).get("message", upload_res.text)
            logger.error(f"Facebook Reel binary upload rejected: {err_msg}")
            raise FacebookPublishError(f"Facebook Reel binary upload failed: {err_msg}")

        # Phase 3: Finalize and Publish
        finish_payload = {
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": caption,
            "access_token": page_access_token
        }
        try:
            finish_res = client.post(init_url, data=finish_payload)
            finish_data = finish_res.json()
        except Exception as e:
            logger.error(f"Failed to publish Facebook Reel: {e}")
            raise FacebookPublishError(f"Facebook Reel publish finish failed: {e}")

        if finish_res.status_code != 200 or not finish_data.get("success", False):
            err_msg = finish_data.get("error", {}).get("message", finish_res.text)
            logger.error(f"Facebook Reel publish failed ({finish_res.status_code}): {err_msg}")
            raise FacebookPublishError(f"Facebook Reel publish failed: {err_msg}")

        reel_url = f"https://www.facebook.com/reel/{video_id}"
        logger.info(f"Successfully published Facebook Reel: {reel_url}")
        return {
            "post_id": video_id,
            "post_url": reel_url
        }

