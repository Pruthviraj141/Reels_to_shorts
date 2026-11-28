import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from app.models import ConnectedAccount, Job, JobStatus, PlatformPublishStatus
from app.services.orchestrator import execute_job_pipeline, _pipeline_lock
from app.services.x_publisher import XPublishError
from app.services.youtube_publisher import YouTubePublishError
from app.services.crypto_service import encrypt_token
from app.routes.auth_x import serializer, STATE_COOKIE_NAME

@pytest.fixture
def connected_accounts(db_session):
    x_acc = ConnectedAccount(
        platform="x",
        platform_user_id="12345",
        username_or_channel_name="test_creator",
        encrypted_access_token=encrypt_token("mock_x_token"),
        encrypted_refresh_token=encrypt_token("mock_x_refresh")
    )
    yt_acc = ConnectedAccount(
        platform="youtube",
        platform_user_id="yt_123",
        username_or_channel_name="Test YT Channel",
        encrypted_access_token=encrypt_token("mock_yt_token"),
        encrypted_refresh_token=encrypt_token("mock_yt_refresh")
    )
    db_session.add(x_acc)
    db_session.add(yt_acc)
    db_session.commit()
    return x_acc, yt_acc

def test_oauth_state_verification(client):
    # Missing cookie should fail
    res = client.get("/auth/x/callback?code=abc&state=xyz")
    assert res.status_code == 400
    assert "cookie missing" in res.text

    # Tampered state signature should fail
    client.cookies.set(STATE_COOKIE_NAME, "tampered.cookie.value")
    res = client.get("/auth/x/callback?code=abc&state=xyz")
    assert res.status_code == 400
    assert "signature" in res.text.lower()

    # Mismatched state should fail
    token = serializer.dumps({"state": "valid_state_1", "code_verifier": "abc"})
    client.cookies.set(STATE_COOKIE_NAME, token)
    res = client.get("/auth/x/callback?code=abc&state=different_state")
    assert res.status_code == 400
    assert "mismatch" in res.text.lower()

def test_prevention_of_overlapping_submissions(client, connected_accounts):
    async def run_overlap_test():
        async with _pipeline_lock:
            # While lock is held, submitting a new job is safely accepted and queued
            response = client.post(
                "/jobs",
                json={"source_url": "https://www.instagram.com/reel/C123abc_/"}
            )
            assert response.status_code == 200
            assert response.json()["status"] == "QUEUED"

    asyncio.run(run_overlap_test())

@patch("app.services.orchestrator.download_instagram_video")
@patch("app.services.orchestrator.validate_and_normalize_video")
@patch("app.services.orchestrator.generate_reel_captions")
@patch("app.services.orchestrator.upload_and_post_to_x")
@patch("app.services.orchestrator.upload_to_youtube_shorts")
def test_x_api_failure_handling(
    mock_yt_upload,
    mock_x_upload,
    mock_captions,
    mock_norm,
    mock_down,
    db_session,
    connected_accounts,
    tmp_path
):
    dummy_video = tmp_path / "reel.mp4"
    dummy_video.write_bytes(b"sample video")

    mock_down.return_value = {
        "video_path": dummy_video,
        "original_caption": "Caption",
        "original_title": "Title",
        "source_username": "creator",
        "duration": 25
    }
    mock_norm.return_value = dummy_video
    mock_captions.return_value = {"x_text": "text", "youtube_title": "title", "youtube_description": "desc"}

    mock_x_upload.side_effect = XPublishError("X API Rate Limit Exceeded")
    mock_yt_upload.return_value = {"video_id": "yt_1", "video_url": "https://youtube.com/watch?v=yt_1"}

    job = Job(source_url="https://www.instagram.com/reel/Cxfailure/", status=JobStatus.RECEIVED)
    db_session.add(job)
    db_session.commit()

    asyncio.run(execute_job_pipeline(job.id))

    db_session.refresh(job)
    assert job.x_status == PlatformPublishStatus.FAILED
    assert job.youtube_status == PlatformPublishStatus.SUCCESS
    assert job.status == JobStatus.PARTIAL_SUCCESS
    assert "Rate Limit" in job.error_message

@patch("app.services.orchestrator.download_instagram_video")
@patch("app.services.orchestrator.validate_and_normalize_video")
@patch("app.services.orchestrator.generate_reel_captions")
@patch("app.services.orchestrator.upload_and_post_to_x")
@patch("app.services.orchestrator.upload_to_youtube_shorts")
def test_partial_success_and_retry_idempotency(
    mock_yt_upload,
    mock_x_upload,
    mock_captions,
    mock_norm,
    mock_down,
    db_session,
    connected_accounts,
    tmp_path
):
    dummy_video = tmp_path / "reel.mp4"
    dummy_video.write_bytes(b"sample video")

    mock_down.return_value = {
        "video_path": dummy_video,
        "original_caption": "My original reel caption",
        "original_title": "Original Title",
        "source_username": "cool_creator",
        "duration": 30
    }
    mock_norm.return_value = dummy_video
    mock_captions.return_value = {
        "x_text": "X caption 🚀",
        "youtube_title": "YT Title",
        "youtube_description": "YT Desc"
    }

    # Step 1: X succeeds, YouTube fails
    mock_x_upload.return_value = {
        "post_id": "x_post_999",
        "post_url": "https://x.com/creator/status/x_post_999"
    }
    mock_yt_upload.side_effect = YouTubePublishError("Simulated YouTube Quota Exceeded")

    job = Job(
        source_url="https://www.instagram.com/reel/C999abc_/",
        status=JobStatus.RECEIVED
    )
    db_session.add(job)
    db_session.commit()

    asyncio.run(execute_job_pipeline(job.id))

    db_session.refresh(job)
    assert job.status == JobStatus.PARTIAL_SUCCESS
    assert job.x_status == PlatformPublishStatus.SUCCESS
    assert job.youtube_status == PlatformPublishStatus.FAILED
    assert job.x_post_id == "x_post_999"
    assert "YouTube Quota" in job.error_message

    # Step 2: Retry with YouTube now succeeding
    mock_x_upload.reset_mock()
    mock_yt_upload.reset_mock()
    mock_yt_upload.side_effect = None
    mock_yt_upload.return_value = {
        "video_id": "yt_vid_888",
        "video_url": "https://www.youtube.com/watch?v=yt_vid_888"
    }

    asyncio.run(execute_job_pipeline(job.id))

    db_session.refresh(job)
    # Check that X upload was NOT repeated
    mock_x_upload.assert_not_called()
    mock_yt_upload.assert_called_once()

    assert job.status == JobStatus.SUCCESS
    assert job.x_status == PlatformPublishStatus.SUCCESS
    assert job.youtube_status == PlatformPublishStatus.SUCCESS
    assert job.youtube_video_id == "yt_vid_888"

@patch("app.services.orchestrator.download_instagram_video")
@patch("app.services.orchestrator.validate_and_normalize_video")
@patch("app.services.orchestrator.generate_reel_captions")
@patch("app.services.orchestrator.upload_and_post_to_x")
def test_single_platform_x_only(
    mock_x_upload,
    mock_captions,
    mock_norm,
    mock_down,
    db_session,
    tmp_path
):
    # Only connect X
    x_acc = ConnectedAccount(
        platform="x",
        platform_user_id="12345",
        username_or_channel_name="test_creator",
        encrypted_access_token=encrypt_token("mock_x_token")
    )
    db_session.add(x_acc)
    db_session.commit()

    dummy_video = tmp_path / "reel.mp4"
    dummy_video.write_bytes(b"sample video")

    mock_down.return_value = {
        "video_path": dummy_video,
        "original_caption": "Only X reel",
        "original_title": "Only X",
        "source_username": "creator",
        "duration": 20
    }
    mock_norm.return_value = dummy_video
    mock_captions.return_value = {"x_text": "X post only 🚀", "youtube_title": "", "youtube_description": ""}
    mock_x_upload.return_value = {"post_id": "x_single_101", "post_url": "https://x.com/creator/status/101"}

    job = Job(source_url="https://www.instagram.com/reel/CsingleX/", status=JobStatus.RECEIVED)
    db_session.add(job)
    db_session.commit()

    asyncio.run(execute_job_pipeline(job.id))

    db_session.refresh(job)
    assert job.status == JobStatus.SUCCESS
    assert job.x_status == PlatformPublishStatus.SUCCESS
    assert job.youtube_status == PlatformPublishStatus.SKIPPED
    assert job.x_post_id == "x_single_101"
