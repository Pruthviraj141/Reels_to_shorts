import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.models import ConnectedAccount, Job, JobStatus, PlatformPublishStatus

def test_api_v1_accounts_endpoint(client, db_session):
    # Add a mock youtube and facebook account
    db_session.add(ConnectedAccount(platform="youtube", username_or_channel_name="TestYT", platform_user_id="yt123"))
    db_session.add(ConnectedAccount(platform="facebook", username_or_channel_name="TestFB", platform_user_id="fb123"))
    db_session.commit()

    res = client.get("/api/v1/accounts")
    assert res.status_code == 200
    data = res.json()
    assert data["youtube"]["connected"] is True
    assert data["youtube"]["channel_name"] == "TestYT"
    assert data["facebook"]["connected"] is True
    assert data["x"]["connected"] is False

def test_api_v1_jobs_destination_youtube_only(client, db_session):
    db_session.add(ConnectedAccount(platform="youtube", username_or_channel_name="TestYT", platform_user_id="yt123"))
    db_session.add(ConnectedAccount(platform="facebook", username_or_channel_name="TestFB", platform_user_id="fb123"))
    db_session.commit()

    with patch("app.routes.api_v1.execute_job_pipeline") as mock_pipeline:
        res = client.post("/api/v1/jobs", json={
            "source_url": "https://www.instagram.com/reel/C7xyz123/",
            "destination": "youtube",
            "shared_text": "Check out this reel!"
        })
        assert res.status_code == 200
        data = res.json()
        assert data["destination"] == "youtube"
        assert data["youtube_status"] == PlatformPublishStatus.PENDING
        assert data["facebook_status"] == PlatformPublishStatus.SKIPPED

def test_api_v1_jobs_destination_facebook_only(client, db_session):
    db_session.add(ConnectedAccount(platform="youtube", username_or_channel_name="TestYT", platform_user_id="yt123"))
    db_session.add(ConnectedAccount(platform="facebook", username_or_channel_name="TestFB", platform_user_id="fb123"))
    db_session.commit()

    with patch("app.routes.api_v1.execute_job_pipeline") as mock_pipeline:
        res = client.post("/api/v1/jobs", json={
            "source_url": "https://www.instagram.com/reel/C7xyz123/",
            "destination": "facebook"
        })
        assert res.status_code == 200
        data = res.json()
        assert data["destination"] == "facebook"
        assert data["youtube_status"] == PlatformPublishStatus.SKIPPED
        assert data["facebook_status"] == PlatformPublishStatus.PENDING

def test_api_v1_jobs_list_and_detail(client, db_session):
    job = Job(
        id="test-job-uuid-1",
        source_url="https://www.instagram.com/reel/C7xyz123/",
        status=JobStatus.SUCCESS,
        youtube_status=PlatformPublishStatus.SUCCESS,
        facebook_status=PlatformPublishStatus.SKIPPED,
        youtube_video_url="https://youtube.com/shorts/test1"
    )
    db_session.add(job)
    db_session.commit()

    res = client.get("/api/v1/jobs")
    assert res.status_code == 200
    jobs = res.json()
    assert len(jobs) >= 1
    assert jobs[0]["id"] == "test-job-uuid-1"

    res_detail = client.get("/api/v1/jobs/test-job-uuid-1")
    assert res_detail.status_code == 200
    assert res_detail.json()["youtube_video_url"] == "https://youtube.com/shorts/test1"
