import re
from pathlib import Path
from urllib.parse import urlparse
import yt_dlp

INSTAGRAM_REEL_PATTERN = re.compile(
    r"^https?://(?:www\.)?instagram\.com/(?:reel|reels|p|tv)/([A-Za-z0-9_-]+)",
    re.IGNORECASE
)

def validate_instagram_url(url: str) -> bool:
    """
    Validates that a URL is a valid Instagram Reel or video post.
    Strictly rejects arbitrary or unsupported domains and paths.
    """
    if not url or not isinstance(url, str):
        return False

    parsed = urlparse(url.strip())
    if parsed.netloc.lower() not in {"instagram.com", "www.instagram.com"}:
        return False

    return bool(INSTAGRAM_REEL_PATTERN.match(url.strip()))

def download_instagram_video(url: str, output_dir: Path) -> dict:
    """
    Downloads an authorized Instagram Reel into the specified isolated output_dir
    using yt-dlp, extracting video file and metadata.
    """
    url = url.strip()
    if not validate_instagram_url(url):
        raise ValueError(
            "Invalid Instagram URL. Only public Instagram Reels and single-video post URLs are supported."
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    out_template = str(output_dir / "%(id)s.%(ext)s")

    from app.config import settings
    cookie_file = None
    # 1. Check explicit cookies file in data dir or project root
    candidate_cookies = [
        settings.DATA_DIR / "cookies.txt",
        Path(__file__).resolve().parent.parent.parent / "cookies.txt"
    ]
    for c in candidate_cookies:
        if c.exists() and c.stat().st_size > 10:
            cookie_file = str(c)
            break

    # 2. If session id is set in settings/env, write to data/cookies.txt
    if not cookie_file and settings.INSTAGRAM_SESSION_ID:
        target_cookie = settings.DATA_DIR / "cookies.txt"
        target_cookie.parent.mkdir(parents=True, exist_ok=True)
        content = (
            "# Netscape HTTP Cookie File\n"
            f".instagram.com\tTRUE\t/\tTRUE\t2147483647\tsessionid\t{settings.INSTAGRAM_SESSION_ID.strip()}\n"
        )
        target_cookie.write_text(content, encoding="utf-8")
        cookie_file = str(target_cookie)

    ydl_opts = {
        "format": "bestvideo[vcodec^=avc1]+bestaudio[acodec^=mp4a]/best[vcodec^=avc1]/bv*+ba/b",
        "merge_output_format": "mp4",
        "outtmpl": out_template,
        "noplaylist": True,
        "writethumbnail": False,
        "writeinfojson": False,
        "writesubtitles": False,
        "writedescription": False,
        "quiet": True,
        "no_warnings": True,
    }

    if cookie_file:
        ydl_opts["cookiefile"] = cookie_file

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            if not info:
                raise ValueError("Failed to extract media information from Instagram.")
    except Exception as e:
        err_msg = str(e)
        # If blocked by Instagram login / datacenter IP gate, attempt residential/elite proxy fallback
        if "login" in err_msg.lower() or "checkpoint" in err_msg.lower() or "rate-limit" in err_msg.lower():
            import logging, requests
            logger = logging.getLogger(__name__)
            logger.info("Instagram blocked anonymous datacenter IP. Attempting proxy fallback...")
            proxy_worked = False
            info = None
            try:
                pr_res = requests.get(
                    "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=http&timeout=4000&country=all&ssl=yes&anonymity=elite",
                    timeout=5
                )
                if pr_res.status_code == 200:
                    candidates = [p.strip() for p in pr_res.text.splitlines() if p.strip()]
                    for cand in candidates[:5]:
                        cand_url = f"http://{cand}"
                        logger.info(f"Retrying Reel download through proxy {cand}...")
                        proxy_opts = dict(ydl_opts)
                        proxy_opts["proxy"] = cand_url
                        proxy_opts["socket_timeout"] = 15
                        try:
                            with yt_dlp.YoutubeDL(proxy_opts) as p_ydl:
                                info = p_ydl.extract_info(url, download=True)
                                if info:
                                    proxy_worked = True
                                    logger.info(f"Successfully downloaded Reel via proxy {cand}!")
                                    break
                        except Exception as pe:
                            logger.warning(f"Proxy {cand} failed: {pe}")
            except Exception as fe:
                logger.warning(f"Could not retrieve proxy list: {fe}")

            if not proxy_worked or not info:
                raise ValueError(
                    "Instagram blocked anonymous download on cloud server. Please paste your Instagram sessionid in Settings -> Instagram Cookie, or run locally."
                )
        else:
            raise ValueError(f"Download failed: {err_msg}")

    # Carousel or image-only check
    entries = info.get("entries")
    if entries:
        info = entries[0]

    original_caption = info.get("description") or info.get("title") or ""
    uploader = info.get("uploader") or info.get("channel") or info.get("uploader_id") or ""
    title = info.get("title") or ""

    # Locate downloaded video file in target directory
    video_files = list(output_dir.glob("*.mp4")) + list(output_dir.glob("*.mkv")) + list(output_dir.glob("*.webm"))
    if not video_files:
        raise ValueError("No video stream found. The Instagram post may be an image, carousel, or private.")

    # Pick largest/most recent video file
    downloaded_video = max(video_files, key=lambda f: f.stat().st_size)

    return {
        "video_path": downloaded_video,
        "original_caption": original_caption.strip(),
        "original_title": title.strip(),
        "source_username": uploader.strip(),
        "duration": info.get("duration")
    }

