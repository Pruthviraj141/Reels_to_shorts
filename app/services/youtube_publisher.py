import logging
from pathlib import Path
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from sqlalchemy.orm import Session

from app.routes.auth_youtube import get_youtube_credentials

logger = logging.getLogger(__name__)

class YouTubePublishError(Exception):
    def __init__(self, message: str, is_ambiguous: bool = False):
        super().__init__(message)
        self.is_ambiguous = is_ambiguous

def upload_to_youtube_shorts(
    video_path: Path,
    title: str,
    description: str,
    visibility: str,
    db: Session
) -> dict:
    """
    Uploads a vertical/square video to YouTube as a Short using resumable chunked upload.
    Visibility is set from user selection (private, unlisted, public).
    """
    creds = get_youtube_credentials(db)
    youtube = build("youtube", "v3", credentials=creds)

    body = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "categoryId": "22"  # People & Blogs
        },
        "status": {
            "privacyStatus": visibility.lower()
        }
    }

    # Resumable media upload in 5MB chunks
    media = MediaFileUpload(
        str(video_path),
        mimetype="video/mp4",
        chunksize=1024 * 1024 * 5,
        resumable=True
    )

    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media
    )

    response = None
    try:
        while response is None:
            status, response = request.next_chunk()
            if status:
                logger.info(f"YouTube upload progress: {int(status.progress() * 100)}%")
    except Exception as e:
        logger.error(f"YouTube resumable upload error: {e}")
        raise YouTubePublishError(f"YouTube upload error: {e}")

    if not response or "id" not in response:
        raise YouTubePublishError("YouTube API did not return a valid video ID.")

    video_id = response["id"]
    video_url = f"https://www.youtube.com/watch?v={video_id}"

    return {
        "video_id": video_id,
        "video_url": video_url
    }

