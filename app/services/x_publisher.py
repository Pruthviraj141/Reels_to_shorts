import asyncio
import logging
import time
from pathlib import Path
import httpx
from sqlalchemy.orm import Session
from app.routes.auth_x import get_valid_x_access_token
from app.models import ConnectedAccount

logger = logging.getLogger(__name__)

CHUNK_SIZE = 4 * 1024 * 1024  # 4 MB chunks for media upload

class XPublishError(Exception):
    def __init__(self, message: str, is_ambiguous: bool = False):
        super().__init__(message)
        self.is_ambiguous = is_ambiguous

async def upload_and_post_to_x(
    video_path: Path,
    caption: str,
    db: Session
) -> dict:
    """
    Executes the chunked media upload flow on X API v2 and publishes the tweet.
    Endpoints:
      1. POST https://api.x.com/2/media/upload/initialize
      2. POST https://api.x.com/2/media/upload/{id}/append
      3. POST https://api.x.com/2/media/upload/{id}/finalize
      4. Poll status if required
      5. POST https://api.x.com/2/tweets
    """
    access_token = await get_valid_x_access_token(db)
    account = db.query(ConnectedAccount).filter_by(platform="x").first()
    username = account.username_or_channel_name if account else "i"

    total_bytes = video_path.stat().st_size
    auth_header = {"Authorization": f"Bearer {access_token}"}
    base_upload_url = "https://api.x.com/2/media/upload"

    async with httpx.AsyncClient(timeout=60.0) as client:
        # 1. INITIALIZE: POST https://api.x.com/2/media/upload/initialize
        init_url = f"{base_upload_url}/initialize"
        init_payload = {
            "media_type": "video/mp4",
            "total_bytes": total_bytes,
            "media_category": "tweet_video"
        }
        init_res = await client.post(init_url, json=init_payload, headers=auth_header)
        if init_res.status_code not in {200, 201, 202}:
            if init_res.status_code == 402 or "credits depleted" in init_res.text.lower():
                raise XPublishError(
                    "X Developer Account Error: 402 Payment Required (Credits Depleted). "
                    "X now requires developer credits on your developer portal to process video uploads."
                )
            raise XPublishError(f"X Media initialize failed ({init_res.status_code}): {init_res.text}")

        init_data = init_res.json().get("data", {})
        media_id = init_data.get("id") or init_res.json().get("media_id_string")
        if not media_id:
            raise XPublishError(f"X Media initialize did not return a media ID: {init_res.text}")

        logger.info(f"X media upload initialized with media_id: {media_id}")

        # 2. APPEND: POST https://api.x.com/2/media/upload/{id}/append
        append_url = f"{base_upload_url}/{media_id}/append"
        segment_index = 0
        with open(video_path, "rb") as f:
            while True:
                chunk = f.read(CHUNK_SIZE)
                if not chunk:
                    break

                files = {"media": ("chunk.mp4", chunk, "application/octet-stream")}
                data = {"segment_index": str(segment_index)}

                append_res = await client.post(
                    append_url,
                    data=data,
                    files=files,
                    headers=auth_header
                )
                if append_res.status_code not in {200, 201, 204}:
                    raise XPublishError(f"X Media append failed at chunk {segment_index}: {append_res.text}")

                segment_index += 1

        # 3. FINALIZE: POST https://api.x.com/2/media/upload/{id}/finalize
        finalize_url = f"{base_upload_url}/{media_id}/finalize"
        fin_res = await client.post(finalize_url, headers=auth_header)
        if fin_res.status_code not in {200, 201, 202}:
            if fin_res.status_code == 402 or "credits depleted" in fin_res.text.lower():
                raise XPublishError(
                    "X Developer Account Error: 402 Payment Required (Credits Depleted). "
                    "Your X Developer App requires pay-per-use credits to finalize video media uploads."
                )
            raise XPublishError(f"X Media finalize failed ({fin_res.status_code}): {fin_res.text}")

        fin_json = fin_res.json()
        processing_info = fin_json.get("data", {}).get("processing_info") or fin_json.get("processing_info")

        # 4. STATUS: Check processing if video transcoding is asynchronous
        max_attempts = 30
        attempt = 0
        while processing_info:
            state = processing_info.get("state")
            if state == "succeeded":
                break
            elif state in {"failed", "rejected"}:
                error_msg = processing_info.get("error", {}).get("message", "Video processing failed on X.")
                raise XPublishError(f"X Video processing failed: {error_msg}")

            check_after = int(processing_info.get("check_after_secs", 3))
            await asyncio.sleep(min(check_after, 5))

            attempt += 1
            if attempt > max_attempts:
                raise XPublishError("X Video processing timed out.")

            status_res = await client.get(
                f"{base_upload_url}/{media_id}",
                headers=auth_header
            )
            if status_res.status_code == 200:
                status_json = status_res.json()
                processing_info = status_json.get("data", {}).get("processing_info") or status_json.get("processing_info")
            else:
                break

        # 5. POST TWEET: POST https://api.x.com/2/tweets
        tweet_url = "https://api.x.com/2/tweets"
        tweet_payload = {
            "text": caption,
            "media": {
                "media_ids": [str(media_id)]
            }
        }

        try:
            tweet_res = await client.post(tweet_url, json=tweet_payload, headers=auth_header)
        except (httpx.TimeoutException, httpx.NetworkError) as net_err:
            raise XPublishError(f"Network error after tweet submission: {net_err}", is_ambiguous=True)

        if tweet_res.status_code not in {200, 201}:
            raise XPublishError(f"X Create Tweet failed ({tweet_res.status_code}): {tweet_res.text}")

        tweet_data = tweet_res.json().get("data", {})
        tweet_id = tweet_data.get("id")
        post_url = f"https://x.com/{username}/status/{tweet_id}"

        return {
            "post_id": tweet_id,
            "post_url": post_url,
            "media_id": media_id
        }
