import asyncio
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from datetime import timezone

from app.config import settings
from app.database import get_db
from app.models import ConnectedAccount, Job, JobStatus, PlatformPublishStatus
from app.services.instagram_downloader import validate_instagram_url
from app.services.orchestrator import execute_job_pipeline, is_pipeline_busy

router = APIRouter(prefix="/api/v1", tags=["api_v1"])

class CreateMobileJobRequest(BaseModel):
    source_url: str
    destination: str | None = "all"  # "youtube", "facebook", "all"
    source_platform: str | None = "instagram"
    shared_text: str | None = None
    user_instructions: str | None = None
    youtube_visibility: str = "public"

@router.get("/accounts")
def get_accounts_status(db: Session = Depends(get_db)):
    """Returns real-time connection status for YouTube and Facebook."""
    yt_account = db.query(ConnectedAccount).filter_by(platform="youtube").first()
    fb_account = db.query(ConnectedAccount).filter_by(platform="facebook").first()
    x_account = db.query(ConnectedAccount).filter_by(platform="x").first()

    fb_connected = bool(fb_account or (settings.FACEBOOK_PAGE_ID and settings.FACEBOOK_PAGE_ACCESS_TOKEN))
    fb_name = fb_account.username_or_channel_name if fb_account else ("Youknow" if settings.FACEBOOK_PAGE_ID else None)

    return {
        "youtube": {
            "connected": bool(yt_account),
            "channel_name": yt_account.username_or_channel_name if yt_account else None,
            "channel_id": yt_account.platform_user_id if yt_account else None
        },
        "facebook": {
            "connected": fb_connected,
            "page_name": fb_name,
            "page_id": settings.FACEBOOK_PAGE_ID
        },
        "x": {
            "connected": bool(x_account),
            "username": x_account.username_or_channel_name if x_account else None
        }
    }

class FacebookTokenRequest(BaseModel):
    token: str

@router.post("/facebook/token")
def update_facebook_token(req: FacebookTokenRequest, db: Session = Depends(get_db)):
    """Exchanges input token for a permanent Page Access Token and saves it."""
    import requests
    from app.services.crypto_service import encrypt_token
    from pathlib import Path

    input_token = req.token.strip()
    if not input_token:
        raise HTTPException(status_code=400, detail="Token cannot be empty")

    app_id = settings.FACEBOOK_APP_ID
    app_secret = settings.FACEBOOK_APP_SECRET
    page_id = settings.FACEBOOK_PAGE_ID

    # 1. Exchange for 60-day user token
    u1 = "https://graph.facebook.com/v21.0/oauth/access_token"
    p1 = {
        "grant_type": "fb_exchange_token",
        "client_id": app_id,
        "client_secret": app_secret,
        "fb_exchange_token": input_token
    }
    r1 = requests.get(u1, params=p1).json()
    long_lived_token = r1.get("access_token", input_token)

    # 2. Get page token
    u2 = f"https://graph.facebook.com/v21.0/{page_id}"
    p2 = {
        "fields": "access_token,name",
        "access_token": long_lived_token
    }
    r2 = requests.get(u2, params=p2).json()
    final_token = r2.get("access_token", input_token)
    page_name = r2.get("name", "Youknow")

    # 3. Verify with debug_token
    u3 = "https://graph.facebook.com/debug_token"
    p3 = {
        "input_token": final_token,
        "access_token": f"{app_id}|{app_secret}"
    }
    r3 = requests.get(u3, params=p3).json()
    data = r3.get("data", {})
    if not data.get("is_valid", False):
        err_msg = data.get("error", {}).get("message", "Token is invalid")
        raise HTTPException(status_code=400, detail=f"Meta rejected token: {err_msg}")

    # 4. Save to database and update in-memory settings
    settings.FACEBOOK_PAGE_ACCESS_TOKEN = final_token
    acc = db.query(ConnectedAccount).filter_by(platform="facebook").first()
    if not acc:
        acc = ConnectedAccount(platform="facebook", platform_user_id=page_id)
        db.add(acc)
    acc.username_or_channel_name = page_name
    acc.encrypted_access_token = encrypt_token(final_token)
    db.commit()

    # 5. Save to .env
    env_path = Path(__file__).resolve().parent.parent.parent / ".env"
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

    return {
        "success": True,
        "page_name": page_name,
        "expires_at": "Never" if data.get("expires_at") == 0 else "Active",
        "message": f"Permanent Page Access Token successfully configured for {page_name}"
    }

class InstagramSessionRequest(BaseModel):
    session_id: str | None = None
    cookies_text: str | None = None

@router.get("/instagram/status")
def get_instagram_status():
    """Checks whether Instagram cookies are configured."""
    has_session = bool(settings.INSTAGRAM_SESSION_ID)
    cookie_file = settings.DATA_DIR / "cookies.txt"
    has_file = cookie_file.exists() and cookie_file.stat().st_size > 10
    return {
        "configured": has_session or has_file,
        "has_session_id": has_session,
        "has_cookies_file": has_file
    }

@router.post("/instagram/session")
def update_instagram_session(req: InstagramSessionRequest):
    """Saves Instagram sessionid or cookies file to bypass cloud rate limits."""
    from pathlib import Path

    cookie_file = settings.DATA_DIR / "cookies.txt"
    settings.DATA_DIR.mkdir(parents=True, exist_ok=True)

    if req.cookies_text and req.cookies_text.strip():
        cookie_file.write_text(req.cookies_text.strip() + "\n", encoding="utf-8")
        return {"success": True, "message": "Instagram cookies.txt saved successfully."}

    session_id = (req.session_id or "").strip()
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id or cookies_text cannot be empty.")

    settings.INSTAGRAM_SESSION_ID = session_id
    content = (
        "# Netscape HTTP Cookie File\n"
        f".instagram.com\tTRUE\t/\tTRUE\t2147483647\tsessionid\t{session_id}\n"
    )
    cookie_file.write_text(content, encoding="utf-8")

    # Update .env
    env_path = Path(__file__).resolve().parent.parent.parent / ".env"
    if env_path.exists():
        text = env_path.read_text(encoding="utf-8")
        lines = []
        found = False
        for line in text.splitlines():
            if line.startswith("INSTAGRAM_SESSION_ID="):
                lines.append(f"INSTAGRAM_SESSION_ID={session_id}")
                found = True
            else:
                lines.append(line)
        if not found:
            lines.append(f"INSTAGRAM_SESSION_ID={session_id}")
        env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return {"success": True, "message": "Instagram session ID successfully saved and activated."}

def calculate_queue_position(job: Job, db: Session) -> int | None:
    if job.status != JobStatus.QUEUED:
        return None
    pos = db.query(Job).filter(
        Job.status == JobStatus.QUEUED,
        Job.created_at <= job.created_at
    ).count()
    return pos

@router.post("/jobs")
async def create_job(
    req: CreateMobileJobRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Submits an Instagram Reel cross-posting job from the mobile app or web.
    If the pipeline is busy, the job is queued without failing or rejecting.
    """
    if not validate_instagram_url(req.source_url):
        raise HTTPException(
            status_code=400,
            detail="Invalid Instagram Reel URL. Only valid Instagram Reel or post links are permitted."
        )

    busy = is_pipeline_busy()

    dest = (req.destination or "all").lower().strip()
    yt_account = db.query(ConnectedAccount).filter_by(platform="youtube").first()
    fb_account = db.query(ConnectedAccount).filter_by(platform="facebook").first()
    fb_connected = bool(fb_account or (settings.FACEBOOK_PAGE_ID and settings.FACEBOOK_PAGE_ACCESS_TOKEN))

    if dest == "youtube" and not yt_account:
        raise HTTPException(status_code=400, detail="YouTube account is not connected.")
    if dest == "facebook" and not fb_connected:
        raise HTTPException(status_code=400, detail="Facebook Page is not connected.")
    if dest == "all" and not (yt_account or fb_connected):
        raise HTTPException(status_code=400, detail="No publishing accounts are connected.")

    # Determine per-platform statuses based on destination target
    yt_status = PlatformPublishStatus.PENDING if (dest in {"all", "youtube"} and yt_account) else PlatformPublishStatus.SKIPPED
    fb_status = PlatformPublishStatus.PENDING if (dest in {"all", "facebook"} and fb_connected) else PlatformPublishStatus.SKIPPED
    x_status = PlatformPublishStatus.SKIPPED

    instructions = req.user_instructions or req.shared_text

    initial_status = JobStatus.QUEUED if busy else JobStatus.RECEIVED
    queue_reason = "In Queue: Waiting for active publishing workflow to complete." if busy else None

    new_job = Job(
        source_url=req.source_url.strip(),
        user_instructions=instructions.strip() if instructions else None,
        youtube_visibility="public",
        status=initial_status,
        queue_reason=queue_reason,
        x_status=x_status,
        youtube_status=yt_status,
        facebook_status=fb_status
    )
    db.add(new_job)
    db.commit()
    db.refresh(new_job)

    if not busy:
        background_tasks.add_task(execute_job_pipeline, new_job.id)

    q_pos = calculate_queue_position(new_job, db) if busy else None

    return {
        "job_id": new_job.id,
        "status": new_job.status,
        "destination": dest,
        "queue_reason": new_job.queue_reason,
        "queue_position": q_pos,
        "youtube_status": new_job.youtube_status,
        "facebook_status": new_job.facebook_status
    }

@router.get("/jobs")
def list_jobs(limit: int = 20, db: Session = Depends(get_db)):
    """Returns list of recent jobs with status, links, and queue details."""
    jobs = db.query(Job).order_by(Job.created_at.desc()).limit(limit).all()
    return [
        {
            "id": j.id,
            "source_url": j.source_url,
            "status": j.status,
            "youtube_status": j.youtube_status,
            "facebook_status": j.facebook_status,
            "youtube_video_url": j.youtube_video_url,
            "facebook_post_url": j.facebook_post_url,
            "scheduled_for": j.scheduled_for.isoformat() if j.scheduled_for else None,
            "queue_reason": j.queue_reason,
            "queue_position": calculate_queue_position(j, db),
            "error_message": j.error_message,
            "created_at": j.created_at.isoformat()
        }
        for j in jobs
    ]

@router.get("/jobs/{job_id}")
def get_job_detail(job_id: str, db: Session = Depends(get_db)):
    """Returns detailed status of a specific job."""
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
        "queue_position": calculate_queue_position(job, db),
        "error_message": job.error_message,
        "created_at": job.created_at.isoformat()
    }

@router.post("/jobs/{job_id}/retry")
async def retry_job(
    job_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Retries failed platform destinations. Queues safely if pipeline is busy."""
    job = db.query(Job).filter_by(id=job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    busy = is_pipeline_busy()

    if job.youtube_status == PlatformPublishStatus.FAILED:
        job.youtube_status = PlatformPublishStatus.PENDING
    if job.facebook_status == PlatformPublishStatus.FAILED:
        job.facebook_status = PlatformPublishStatus.PENDING

    job.error_message = None

    if busy:
        job.status = JobStatus.QUEUED
        job.scheduled_for = None
        job.queue_reason = "In Queue: Waiting for current Reel to finish."
        db.commit()
        return {
            "job_id": job.id,
            "status": job.status,
            "queue_position": calculate_queue_position(job, db),
            "message": "Job queued for retry. Will run next automatically."
        }

    job.status = JobStatus.RECEIVED
    job.scheduled_for = None
    job.queue_reason = None
    db.commit()

    background_tasks.add_task(execute_job_pipeline, job.id)
    return {"job_id": job.id, "status": job.status}

@router.post("/jobs/{job_id}/run_now")
async def run_now_job(
    job_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Triggers an auto-queued job immediately on demand. Queues if busy."""
    job = db.query(Job).filter_by(id=job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    busy = is_pipeline_busy()

    if job.youtube_status == PlatformPublishStatus.QUEUED:
        job.youtube_status = PlatformPublishStatus.PENDING
    if job.facebook_status == PlatformPublishStatus.QUEUED:
        job.facebook_status = PlatformPublishStatus.PENDING

    job.scheduled_for = None
    job.error_message = None

    if busy:
        job.status = JobStatus.QUEUED
        job.queue_reason = "In Queue: Prioritized to run right after current Reel."
        db.commit()
        return {
            "job_id": job.id,
            "status": job.status,
            "queue_position": calculate_queue_position(job, db),
            "message": "Job prioritized in queue. Will execute next."
        }

    job.status = JobStatus.RECEIVED
    job.queue_reason = None
    db.commit()

    background_tasks.add_task(execute_job_pipeline, job.id)
    return {"job_id": job.id, "status": job.status}

