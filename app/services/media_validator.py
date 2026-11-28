import json
import logging
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)

class MediaValidationError(Exception):
    pass

def inspect_media(video_path: Path) -> dict:
    """
    Inspects media file codecs, dimensions, duration, and container format using ffprobe.
    """
    if not video_path.exists() or video_path.stat().st_size == 0:
        raise MediaValidationError(f"Video file does not exist or is empty: {video_path}")

    cmd = [
        "ffprobe",
        "-v", "quiet",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        str(video_path)
    ]

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(proc.stdout)
    except subprocess.CalledProcessError as e:
        raise MediaValidationError(f"FFprobe failed to inspect media: {e.stderr}")
    except json.JSONDecodeError:
        raise MediaValidationError("FFprobe returned invalid metadata format.")

    streams = data.get("streams", [])
    format_info = data.get("format", {})

    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not video_stream:
        raise MediaValidationError("No video stream detected in media file.")

    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    width = int(video_stream.get("width") or 0)
    height = int(video_stream.get("height") or 0)
    vcodec = video_stream.get("codec_name", "").lower()
    acodec = audio_stream.get("codec_name", "").lower() if audio_stream else "none"

    duration = float(format_info.get("duration") or video_stream.get("duration") or 0.0)
    size_bytes = int(format_info.get("size") or video_path.stat().st_size)

    aspect_ratio = width / height if height > 0 else 0.0

    return {
        "file_path": video_path,
        "size_bytes": size_bytes,
        "duration": duration,
        "width": width,
        "height": height,
        "aspect_ratio": aspect_ratio,
        "video_codec": vcodec,
        "audio_codec": acodec,
        "format_name": format_info.get("format_name", "")
    }

def validate_and_normalize_video(video_path: Path, output_dir: Path) -> Path:
    """
    Validates that the video qualifies for YouTube Shorts and X:
    - Square or vertical aspect ratio (aspect_ratio <= 1.05)
    - Duration <= 180 seconds
    - H.264 video and AAC audio in MP4 container.
    Transcodes only if codecs/container are non-standard.
    """
    info = inspect_media(video_path)

    # Validate Shorts duration (<= 180s)
    if info["duration"] > 180.0:
        raise MediaValidationError(
            f"Video duration ({info['duration']:.1f}s) exceeds YouTube Shorts maximum limit of 180 seconds."
        )

    # Validate aspect ratio: Must be square or vertical (height >= width)
    # Allows small tolerance (e.g. 1.05 for square)
    if info["aspect_ratio"] > 1.05:
        raise MediaValidationError(
            f"Video aspect ratio ({info['width']}x{info['height']}) is horizontal. "
            "YouTube Shorts and Reels require square or vertical video."
        )

    # Check if remuxing or transcoding is needed
    needs_transcode = False
    if info["video_codec"] != "h264":
        needs_transcode = True
    if info["audio_codec"] not in {"aac", "none"}:
        needs_transcode = True
    if video_path.suffix.lower() != ".mp4":
        needs_transcode = True

    if not needs_transcode:
        return video_path

    # Transcode to H.264 / AAC MP4 with high quality and faststart
    normalized_path = output_dir / f"normalized_{video_path.stem}.mp4"
    logger.info(f"Normalizing media {video_path} to {normalized_path}")

    cmd = [
        "ffmpeg",
        "-y",
        "-i", str(video_path),
        "-c:v", "libx264",
        "-crf", "23",
        "-preset", "ultrafast",
        "-threads", "1",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        str(normalized_path)
    ]

    try:
        subprocess.run(cmd, capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError as e:
        raise MediaValidationError(f"FFmpeg normalization failed: {e.stderr}")

    return normalized_path

