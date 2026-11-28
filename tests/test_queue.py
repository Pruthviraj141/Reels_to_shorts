from datetime import datetime, timezone
import pytest
from app.models import Job, JobStatus, PlatformPublishStatus
from app.services.orchestrator import get_next_youtube_quota_reset

def test_next_youtube_quota_reset_in_future():
    reset_time = get_next_youtube_quota_reset()
    now = datetime.now(timezone.utc)
    assert reset_time > now
    assert reset_time.hour == 8
    assert reset_time.minute == 5

def test_queued_job_creation_and_status(db_session):
    reset_time = get_next_youtube_quota_reset()
    job = Job(
        source_url="https://www.instagram.com/reel/Dfe67bYunDQ/",
        status=JobStatus.QUEUED,
        youtube_status=PlatformPublishStatus.QUEUED,
        scheduled_for=reset_time,
        queue_reason="Daily YouTube Quota Exceeded (10,000 units limit reached)"
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)

    assert job.status == JobStatus.QUEUED
    assert job.youtube_status == PlatformPublishStatus.QUEUED
    assert job.scheduled_for.year == reset_time.year
    assert job.scheduled_for.month == reset_time.month
    assert job.scheduled_for.day == reset_time.day
    assert job.scheduled_for.hour == reset_time.hour
    assert job.scheduled_for.minute == reset_time.minute

def test_run_now_queued_job(client, db_session):
    reset_time = get_next_youtube_quota_reset()
    job = Job(
        source_url="https://www.instagram.com/reel/Dfe67bYunDQ/",
        status=JobStatus.QUEUED,
        youtube_status=PlatformPublishStatus.QUEUED,
        scheduled_for=reset_time,
        queue_reason="Daily YouTube Quota Exceeded"
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)

    res = client.post(f"/jobs/{job.id}/run_now")
    assert res.status_code == 200
    assert res.json()["status"] == JobStatus.RECEIVED
