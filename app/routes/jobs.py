import asyncio
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, HttpUrl
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ConnectedAccount, Job, JobStatus, PlatformPublishStatus
from app.services.instagram_downloader import validate_instagram_url
from app.services.orchestrator import execute_job_pipeline, is_pipeline_busy

router = APIRouter(prefix="/jobs", tags=["jobs"])

class CreateJobRequest(BaseModel):
    source_url: str
    user_instructions: str | None = None
    youtube_visibility: str = "public"

class JobStatusResponse(BaseModel):
    id: str
    source_url: str
    status: str
    x_status: str
    youtube_status: str
    facebook_status: str
    x_post_url: str | None = None
    youtube_video_url: str | None = None
    facebook_post_url: str | None = None
    generated_x_caption: str | None = None
    generated_youtube_title: str | None = None
    scheduled_for: str | None = None
    queue_reason: str | None = None
    error_message: str | None = None
    created_at: str

@router.post("")
async def create_job(
    req: CreateJobRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Submits an Instagram Reel cross-posting job.
    Enforces that at least one account is connected and prevents overlapping runs.
    """
    x_account = db.query(ConnectedAccount).filter_by(platform="x").first()
    yt_account = db.query(ConnectedAccount).filter_by(platform="youtube").first()
    fb_account = db.query(ConnectedAccount).filter_by(platform="facebook").first()
    from app.config import settings
    fb_connected = bool(fb_account or (settings.FACEBOOK_PAGE_ID and settings.FACEBOOK_PAGE_ACCESS_TOKEN))

    if not x_account and not yt_account and not fb_connected:
        raise HTTPException(
            status_code=400,
            detail="Please connect at least one account (YouTube, Facebook, or X) before publishing."
        )

    if not validate_instagram_url(req.source_url):
        raise HTTPException(
            status_code=400,
            detail="Invalid Instagram Reel URL. Only valid Instagram Reel or post links are permitted."
        )

    busy = is_pipeline_busy()

    visibility = req.youtube_visibility.lower() if req.youtube_visibility else "public"
    if visibility not in {"private", "unlisted", "public"}:
        visibility = "public"

    initial_status = JobStatus.QUEUED if busy else JobStatus.RECEIVED
    queue_reason = "In Queue: Waiting for previous publishing workflow to complete." if busy else None

    new_job = Job(
        source_url=req.source_url.strip(),
        user_instructions=req.user_instructions.strip() if req.user_instructions else None,
        youtube_visibility=visibility,
        status=initial_status,
        queue_reason=queue_reason,
        x_status=PlatformPublishStatus.PENDING if x_account else PlatformPublishStatus.SKIPPED,
        youtube_status=PlatformPublishStatus.PENDING if yt_account else PlatformPublishStatus.SKIPPED,
        facebook_status=PlatformPublishStatus.PENDING if fb_connected else PlatformPublishStatus.SKIPPED
    )
    db.add(new_job)
    db.commit()
    db.refresh(new_job)

    # Spawn background pipeline execution if not busy
    if not busy:
        background_tasks.add_task(execute_job_pipeline, new_job.id)

    return {"job_id": new_job.id, "status": new_job.status}

@router.get("/{job_id}/status")
def get_job_status(job_id: str, db: Session = Depends(get_db)):
    """Polls real-time job and platform publishing statuses."""
    job = db.query(Job).filter_by(id=job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    return {
        "id": job.id,
        "source_url": job.source_url,
        "status": job.status,
        "x_status": job.x_status,
        "youtube_status": job.youtube_status,
        "facebook_status": job.facebook_status,
        "x_post_url": job.x_post_url,
        "youtube_video_url": job.youtube_video_url,
        "facebook_post_url": job.facebook_post_url,
        "generated_x_caption": job.generated_x_caption,
        "generated_youtube_title": job.generated_youtube_title,
        "scheduled_for": job.scheduled_for.isoformat() if job.scheduled_for else None,
        "queue_reason": job.queue_reason,
        "error_message": job.error_message,
        "created_at": job.created_at.isoformat()
    }

@router.post("/{job_id}/retry")
async def retry_job(
    job_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Retries failed destination(s) for a job without re-posting to successful ones.
    """
    job = db.query(Job).filter_by(id=job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if (job.x_status in {PlatformPublishStatus.SUCCESS, PlatformPublishStatus.SKIPPED} and
        job.youtube_status in {PlatformPublishStatus.SUCCESS, PlatformPublishStatus.SKIPPED} and
        job.facebook_status in {PlatformPublishStatus.SUCCESS, PlatformPublishStatus.SKIPPED}):
        raise HTTPException(status_code=400, detail="Job has already succeeded completely.")

    if is_pipeline_busy():
        raise HTTPException(
            status_code=429,
            detail="Another job is currently running. Please wait before retrying."
        )

    # Reset failed/queued status to pending
    if job.x_status != PlatformPublishStatus.SUCCESS and job.x_status != PlatformPublishStatus.SKIPPED:
        job.x_status = PlatformPublishStatus.PENDING
    if job.youtube_status != PlatformPublishStatus.SUCCESS and job.youtube_status != PlatformPublishStatus.SKIPPED:
        job.youtube_status = PlatformPublishStatus.PENDING
    if job.facebook_status != PlatformPublishStatus.SUCCESS and job.facebook_status != PlatformPublishStatus.SKIPPED:
        job.facebook_status = PlatformPublishStatus.PENDING

    job.status = JobStatus.RECEIVED
    job.error_message = None
    job.scheduled_for = None
    job.queue_reason = None
    db.commit()

    background_tasks.add_task(execute_job_pipeline, job.id)

    return {"job_id": job.id, "status": job.status}

@router.post("/{job_id}/run_now")
async def run_queued_job_now(
    job_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Immediately triggers a QUEUED job without waiting for its scheduled quota reset time.
    """
    job = db.query(Job).filter_by(id=job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if is_pipeline_busy():
        raise HTTPException(
            status_code=429,
            detail="Another job is currently running. Please wait a moment."
        )

    # Reset any queued target to pending
    if job.youtube_status == PlatformPublishStatus.QUEUED:
        job.youtube_status = PlatformPublishStatus.PENDING
    if job.facebook_status == PlatformPublishStatus.QUEUED:
        job.facebook_status = PlatformPublishStatus.PENDING

    job.status = JobStatus.RECEIVED
    job.scheduled_for = None
    job.queue_reason = None
    db.commit()

    background_tasks.add_task(execute_job_pipeline, job.id)
    return {"job_id": job.id, "status": job.status}
