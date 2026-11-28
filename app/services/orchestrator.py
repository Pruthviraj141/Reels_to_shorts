import asyncio
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import ConnectedAccount, Job, JobStatus, PlatformPublishStatus
from app.services.caption_service import generate_reel_captions
from app.services.cleanup_service import temporary_job_directory
from app.services.facebook_publisher import FacebookPublishError, upload_to_facebook_reels
from app.services.instagram_downloader import download_instagram_video, validate_instagram_url
from app.services.media_validator import validate_and_normalize_video
from app.services.x_publisher import XPublishError, upload_and_post_to_x
from app.services.youtube_publisher import YouTubePublishError, upload_to_youtube_shorts

logger = logging.getLogger(__name__)

# Async lock preventing overlapping pipeline runs
_pipeline_lock = asyncio.Lock()

def is_pipeline_busy() -> bool:
    return _pipeline_lock.locked()

def check_and_trigger_next_queued_job():
    """
    Checks for the next queued job whose scheduled time has arrived (or is None)
    and immediately triggers its pipeline if the pipeline lock is free.
    """
    if is_pipeline_busy():
        return
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        next_job = db.query(Job).filter(
            Job.status == JobStatus.QUEUED,
            (Job.scheduled_for == None) | (Job.scheduled_for <= now)  # noqa: E711
        ).order_by(Job.created_at.asc()).first()
        if next_job:
            logger.info(f"Auto-triggering next queued job {next_job.id} from queue.")
            asyncio.create_task(execute_job_pipeline(next_job.id))
    except Exception as e:
        logger.error(f"Error checking next queued job: {e}")
    finally:
        db.close()

def get_next_youtube_quota_reset() -> datetime:
    """
    YouTube API daily quota resets at midnight Pacific Time (08:00 UTC / 1:30 PM IST).
    Returns the next UTC timestamp for the reset window.
    """
    now = datetime.now(timezone.utc)
    target = now.replace(hour=8, minute=5, second=0, microsecond=0)
    if now >= target:
        target += timedelta(days=1)
    return target

async def execute_job_pipeline(job_id: str):
    """
    Executes the complete one-click cross-posting pipeline for a job.
    Guarantees temporary directory cleanup in a try...finally block.
    Supports quota detection and auto-queueing for YouTube and Facebook.
    """
    async with _pipeline_lock:
        db: Session = SessionLocal()
        try:
            job = db.query(Job).filter_by(id=job_id).first()
            if not job:
                logger.error(f"Job {job_id} not found.")
                return

            # Check accounts - require at least one connected
            x_account = db.query(ConnectedAccount).filter_by(platform="x").first()
            yt_account = db.query(ConnectedAccount).filter_by(platform="youtube").first()
            fb_account = db.query(ConnectedAccount).filter_by(platform="facebook").first()
            from app.config import settings
            fb_connected = bool(fb_account or (settings.FACEBOOK_PAGE_ID and settings.FACEBOOK_PAGE_ACCESS_TOKEN))

            if not x_account and not yt_account and not fb_connected:
                job.status = JobStatus.FAILED
                job.error_message = "No accounts connected. Please connect at least YouTube, Facebook, or X."
                db.commit()
                return

            if not x_account:
                job.x_status = PlatformPublishStatus.SKIPPED
            if not yt_account:
                job.youtube_status = PlatformPublishStatus.SKIPPED
            if not fb_connected:
                job.facebook_status = PlatformPublishStatus.SKIPPED
            db.commit()

            if not validate_instagram_url(job.source_url):
                job.status = JobStatus.FAILED
                job.error_message = "Invalid Instagram Reel URL."
                db.commit()
                return

            # Temporary directory scope
            with temporary_job_directory(job_id) as temp_dir:
                try:
                    # 1. DOWNLOADING
                    job.status = JobStatus.DOWNLOADING
                    db.commit()
                    download_res = await asyncio.to_thread(download_instagram_video, job.source_url, temp_dir)
                    raw_video_path = download_res["video_path"]

                    # 2. EXTRACTING_METADATA
                    job.status = JobStatus.EXTRACTING_METADATA
                    job.original_caption = download_res["original_caption"]
                    job.original_title = download_res["original_title"]
                    job.source_username = download_res["source_username"]
                    db.commit()

                    # 3. VALIDATING_VIDEO
                    job.status = JobStatus.VALIDATING_VIDEO
                    db.commit()
                    valid_video_path = await asyncio.to_thread(validate_and_normalize_video, raw_video_path, temp_dir)

                    # 4. GENERATING_CAPTION (if not already generated)
                    if not job.generated_youtube_title or not job.generated_facebook_caption:
                        job.status = JobStatus.GENERATING_CAPTION
                        db.commit()
                        caption_input = (job.original_caption or "").strip()
                        instructions_input = (job.user_instructions or "").strip()
                        if not caption_input and not instructions_input:
                            caption_input = f"Trending short video reel by @{job.source_username or 'creator'}"
                        captions = await asyncio.to_thread(
                            generate_reel_captions,
                            original_caption=caption_input,
                            source_username=job.source_username or "",
                            user_instructions=instructions_input
                        )
                        job.generated_x_caption = captions["x_text"]
                        job.generated_youtube_title = captions["youtube_title"]
                        job.generated_youtube_description = captions["youtube_description"]
                        job.generated_facebook_caption = f"{captions['x_text']}\n\n{captions['youtube_description']}"
                        db.commit()

                    # 5. UPLOADING_X (skip if not connected or already SUCCESS)
                    if x_account and job.x_status not in {PlatformPublishStatus.SUCCESS, PlatformPublishStatus.SKIPPED}:
                        job.status = JobStatus.UPLOADING_X
                        job.x_status = PlatformPublishStatus.PROCESSING
                        db.commit()
                        try:
                            x_res = await upload_and_post_to_x(
                                video_path=valid_video_path,
                                caption=job.generated_x_caption or "Check out this reel! 🚀",
                                db=db
                            )
                            job.x_status = PlatformPublishStatus.SUCCESS
                            job.x_post_id = x_res["post_id"]
                            job.x_post_url = x_res["post_url"]
                            db.commit()
                        except XPublishError as xe:
                            logger.error(f"X publishing failed: {xe}")
                            job.x_status = PlatformPublishStatus.UNKNOWN if xe.is_ambiguous else PlatformPublishStatus.FAILED
                            job.error_message = (job.error_message or "") + f" [X: {str(xe)}]"
                            db.commit()
                        except Exception as xe:
                            logger.error(f"Unexpected X error: {xe}")
                            job.x_status = PlatformPublishStatus.FAILED
                            job.error_message = (job.error_message or "") + f" [X: {str(xe)}]"
                            db.commit()

                    # 6. UPLOADING_YOUTUBE (skip if not connected or already SUCCESS)
                    if yt_account and job.youtube_status not in {PlatformPublishStatus.SUCCESS, PlatformPublishStatus.SKIPPED}:
                        job.status = JobStatus.UPLOADING_YOUTUBE
                        job.youtube_status = PlatformPublishStatus.PROCESSING
                        db.commit()
                        try:
                            # Run synchronous Google API call in threadpool
                            yt_res = await asyncio.to_thread(
                                upload_to_youtube_shorts,
                                video_path=valid_video_path,
                                title=job.generated_youtube_title or "Reel Short",
                                description=job.generated_youtube_description or "",
                                visibility=job.youtube_visibility or "private",
                                db=db
                            )
                            job.youtube_status = PlatformPublishStatus.SUCCESS
                            job.youtube_video_id = yt_res["video_id"]
                            job.youtube_video_url = yt_res["video_url"]
                            db.commit()
                        except YouTubePublishError as ye:
                            logger.error(f"YouTube publishing failed: {ye}")
                            err_str = str(ye).lower()
                            if "quotaexceeded" in err_str or "dailylimitexceeded" in err_str or "ratelimitexceeded" in err_str:
                                job.youtube_status = PlatformPublishStatus.QUEUED
                                job.scheduled_for = get_next_youtube_quota_reset()
                                job.queue_reason = "YouTube daily quota reached. Auto-queued for next 24-hr reset."
                                logger.warning(f"YouTube quota exceeded for job {job_id}. Auto-queued.")
                            else:
                                job.youtube_status = PlatformPublishStatus.UNKNOWN if ye.is_ambiguous else PlatformPublishStatus.FAILED
                            job.error_message = (job.error_message or "") + f" [YouTube: {str(ye)}]"
                            db.commit()
                        except Exception as ye:
                            logger.error(f"Unexpected YouTube error: {ye}")
                            job.youtube_status = PlatformPublishStatus.FAILED
                            job.error_message = (job.error_message or "") + f" [YouTube: {str(ye)}]"
                            db.commit()

                    # 7. UPLOADING_FACEBOOK (skip if not connected or already SUCCESS)
                    if fb_connected and job.facebook_status not in {PlatformPublishStatus.SUCCESS, PlatformPublishStatus.SKIPPED}:
                        job.status = JobStatus.UPLOADING_FACEBOOK
                        job.facebook_status = PlatformPublishStatus.PROCESSING
                        db.commit()
                        try:
                            fb_caption = job.generated_facebook_caption or job.generated_x_caption or "New Reel 🚀"
                            fb_res = await asyncio.to_thread(
                                upload_to_facebook_reels,
                                video_path=valid_video_path,
                                caption=fb_caption,
                                db=db
                            )
                            job.facebook_status = PlatformPublishStatus.SUCCESS
                            job.facebook_post_id = fb_res["post_id"]
                            job.facebook_post_url = fb_res["post_url"]
                            db.commit()
                        except FacebookPublishError as fe:
                            logger.error(f"Facebook publishing failed: {fe}")
                            if fe.is_quota_error:
                                job.facebook_status = PlatformPublishStatus.QUEUED
                                job.scheduled_for = datetime.now(timezone.utc) + timedelta(hours=24)
                                job.queue_reason = "Facebook Reel rate limit reached. Auto-queued for next 24-hr window."
                                logger.warning(f"Facebook quota limit reached for job {job_id}. Auto-queued.")
                            else:
                                job.facebook_status = PlatformPublishStatus.FAILED
                            job.error_message = (job.error_message or "") + f" [Facebook: {str(fe)}]"
                            db.commit()
                        except Exception as fe:
                            logger.error(f"Unexpected Facebook error: {fe}")
                            job.facebook_status = PlatformPublishStatus.FAILED
                            job.error_message = (job.error_message or "") + f" [Facebook: {str(fe)}]"
                            db.commit()

                finally:
                    # 8. CLEANUP
                    job.status = JobStatus.CLEANUP
                    db.commit()

            # Determine final status based on connected non-skipped targets
            targets = []
            if x_account and job.x_status != PlatformPublishStatus.SKIPPED:
                targets.append(job.x_status)
            if yt_account and job.youtube_status != PlatformPublishStatus.SKIPPED:
                targets.append(job.youtube_status)
            if fb_connected and job.facebook_status != PlatformPublishStatus.SKIPPED:
                targets.append(job.facebook_status)

            if any(s == PlatformPublishStatus.QUEUED for s in targets):
                job.status = JobStatus.QUEUED
            elif targets and all(s == PlatformPublishStatus.SUCCESS for s in targets):
                job.status = JobStatus.SUCCESS
                job.completed_at = datetime.now(timezone.utc)
            elif any(s == PlatformPublishStatus.SUCCESS for s in targets):
                job.status = JobStatus.PARTIAL_SUCCESS
                job.completed_at = datetime.now(timezone.utc)
            else:
                job.status = JobStatus.FAILED
                job.completed_at = datetime.now(timezone.utc)

            db.commit()

        except Exception as e:
            logger.error(f"Fatal error in pipeline for job {job_id}: {e}")
            job = db.query(Job).filter_by(id=job_id).first()
            if job:
                job.status = JobStatus.FAILED
                job.error_message = f"Pipeline execution failure: {str(e)}"
                job.completed_at = datetime.now(timezone.utc)
                db.commit()
        finally:
            db.close()

    # Outside the pipeline lock: immediately check and run next queued job if available
    check_and_trigger_next_queued_job()

