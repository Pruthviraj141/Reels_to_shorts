from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

from app.services.instagram_downloader import (
    validate_instagram_url,
    download_instagram_video
)
from app.services.media_validator import (
    inspect_media,
    validate_and_normalize_video,
    MediaValidationError
)

def test_instagram_url_validation_accepts_valid():
    valid_urls = [
        "https://www.instagram.com/reel/C8xyz123_/",
        "https://instagram.com/reel/C8xyz123",
        "https://www.instagram.com/p/C8xyz123/",
        "https://instagram.com/tv/C8xyz123/"
    ]
    for url in valid_urls:
        assert validate_instagram_url(url) is True

def test_instagram_url_validation_rejects_unsupported():
    invalid_urls = [
        "https://www.youtube.com/watch?v=123",
        "https://www.tiktok.com/@user/video/123",
        "https://instagram.com/username",
        "https://notinstagram.com/reel/123",
        "file:///etc/passwd",
        "",
        None
    ]
    for url in invalid_urls:
        assert validate_instagram_url(url) is False

@patch("yt_dlp.YoutubeDL")
def test_downloader_metadata_extraction(mock_ydl_class, tmp_path):
    mock_instance = MagicMock()
    mock_ydl_class.return_value.__enter__.return_value = mock_instance

    # Mock downloaded dummy file
    dummy_video = tmp_path / "test_reel.mp4"
    dummy_video.write_bytes(b"dummy video bytes")

    mock_instance.extract_info.return_value = {
        "title": "Amazing Reel Title",
        "description": "Original reel caption text with #tags",
        "uploader": "creator123",
        "duration": 45
    }

    res = download_instagram_video("https://www.instagram.com/reel/test1234/", tmp_path)
    assert res["original_caption"] == "Original reel caption text with #tags"
    assert res["source_username"] == "creator123"
    assert res["duration"] == 45
    assert res["video_path"].name == "test_reel.mp4"

def test_media_validator_aspect_ratio_and_duration(tmp_path):
    # Test horizontal video rejection
    video = tmp_path / "horizontal.mp4"
    video.write_bytes(b"sample")

    with patch("app.services.media_validator.inspect_media") as mock_inspect:
        mock_inspect.return_value = {
            "file_path": video,
            "size_bytes": 1000,
            "duration": 50.0,
            "width": 1920,
            "height": 1080,
            "aspect_ratio": 1.77,  # Horizontal
            "video_codec": "h264",
            "audio_codec": "aac",
            "format_name": "mp4"
        }
        with pytest.raises(MediaValidationError, match="horizontal"):
            validate_and_normalize_video(video, tmp_path)

        # Test duration > 180s rejection
        mock_inspect.return_value["aspect_ratio"] = 0.5625  # 9:16 vertical
        mock_inspect.return_value["duration"] = 195.0
        with pytest.raises(MediaValidationError, match="exceeds YouTube Shorts maximum limit"):
            validate_and_normalize_video(video, tmp_path)

        # Test valid vertical video passing without transcoding
        mock_inspect.return_value["duration"] = 60.0
        out_path = validate_and_normalize_video(video, tmp_path)
        assert out_path == video

