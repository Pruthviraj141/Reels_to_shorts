import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, DateTime, Integer, Enum
from app.database import Base

def utcnow():
    return datetime.now(timezone.utc)

class JobStatus:
    RECEIVED = "RECEIVED"
    DOWNLOADING = "DOWNLOADING"
    EXTRACTING_METADATA = "EXTRACTING_METADATA"
    VALIDATING_VIDEO = "VALIDATING_VIDEO"
    GENERATING_CAPTION = "GENERATING_CAPTION"
    UPLOADING_X = "UPLOADING_X"
    UPLOADING_YOUTUBE = "UPLOADING_YOUTUBE"
    UPLOADING_FACEBOOK = "UPLOADING_FACEBOOK"
    CLEANUP = "CLEANUP"
    SUCCESS = "SUCCESS"
    PARTIAL_SUCCESS = "PARTIAL_SUCCESS"
    QUEUED = "QUEUED"
    FAILED = "FAILED"

class PlatformPublishStatus:
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    QUEUED = "QUEUED"
    UNKNOWN = "UNKNOWN"

class Job(Base):
    __tablename__ = "jobs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    source_url = Column(String(500), nullable=False)
    source_platform = Column(String(50), default="instagram", nullable=False)
    original_caption = Column(Text, nullable=True)
    original_title = Column(String(500), nullable=True)
    source_username = Column(String(100), nullable=True)
    
    user_instructions = Column(Text, nullable=True)
    youtube_visibility = Column(String(20), default="public", nullable=False)

    generated_x_caption = Column(Text, nullable=True)
    generated_youtube_title = Column(String(200), nullable=True)
    generated_youtube_description = Column(Text, nullable=True)
    generated_facebook_caption = Column(Text, nullable=True)

    status = Column(String(50), default=JobStatus.RECEIVED, nullable=False)
    x_status = Column(String(20), default=PlatformPublishStatus.PENDING, nullable=False)
    youtube_status = Column(String(20), default=PlatformPublishStatus.PENDING, nullable=False)
    facebook_status = Column(String(20), default=PlatformPublishStatus.PENDING, nullable=False)

    x_post_id = Column(String(100), nullable=True)
    youtube_video_id = Column(String(100), nullable=True)
    facebook_post_id = Column(String(100), nullable=True)

    x_post_url = Column(String(500), nullable=True)
    youtube_video_url = Column(String(500), nullable=True)
    facebook_post_url = Column(String(500), nullable=True)

    scheduled_for = Column(DateTime, nullable=True)
    queue_reason = Column(String(200), nullable=True)

    error_message = Column(Text, nullable=True)

    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)

class ConnectedAccount(Base):
    __tablename__ = "connected_accounts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    platform = Column(String(50), unique=True, nullable=False)  # 'x' or 'youtube'
    platform_user_id = Column(String(100), nullable=True)
    username_or_channel_name = Column(String(200), nullable=True)
    encrypted_access_token = Column(Text, nullable=True)
    encrypted_refresh_token = Column(Text, nullable=True)
    token_expiry = Column(DateTime, nullable=True)
    connected_at = Column(DateTime, default=utcnow, nullable=False)

