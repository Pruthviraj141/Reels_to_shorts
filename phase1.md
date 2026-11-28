
# PROJECT: LOCAL INSTAGRAM REEL TO X + YOUTUBE CROSS-POSTER

## 1. Project Objective

Build Phase 1 of a local Instagram-to-X-and-YouTube cross-posting application.

This is a LOCALHOST MVP. Do not implement production infrastructure yet.

The application must allow me to:

1. Connect my own X account using OAuth 2.0.
2. Connect my own YouTube channel using Google OAuth 2.0.
3. Paste an Instagram Reel/video-post URL into a local web form.
4. Download the permitted, accessible video using yt-dlp.
5. Extract the original Instagram caption and metadata.
6. Generate an extremely short caption using Groq GPT-OSS 20B.
7. Upload the video to my connected X account.
8. Upload the same video to my connected YouTube channel.
9. Display the publishing results and direct links.
10. Completely delete all temporary video files after upload attempts finish.

The application should perform the publishing workflow with one button.

Project name: LocalCrossPoster

IMPORTANT:
- Use Python.
- Use a virtual environment (.venv).
- Use FastAPI.
- Use SQLite.
- Use yt-dlp and FFmpeg.
- Use Groq GPT-OSS.
- Use official X API.
- Use official YouTube Data API v3.
- Run only on 127.0.0.1.
- Do not use Cloudflare, EC2, Redis, Docker, or external database services in Phase 1.

Only process content I own or have permission to reuse, and respect source-platform access restrictions.

---

## 2. Technology Stack

Backend:
- Python 3.11+
- FastAPI
- Uvicorn
- SQLite
- SQLAlchemy
- Pydantic Settings

Frontend:
- HTML
- CSS
- JavaScript
- Jinja2 templates

Video:
- yt-dlp
- FFmpeg
- FFprobe

AI:
- Groq Python SDK
- Model: openai/gpt-oss-20b

X:
- X API v2
- OAuth 2.0 Authorization Code Flow with PKCE
- Chunked Media Upload API
- Create Post API

YouTube:
- YouTube Data API v3
- google-api-python-client
- google-auth-oauthlib
- Resumable video upload

Security:
- python-dotenv
- cryptography (Fernet)
- Authlib or a correctly implemented OAuth 2.0 PKCE flow
- Secure OAuth state validation

Testing:
- pytest
- unittest.mock

---

## 3. Project Structure

Create a clean, modular structure:

local-crossposter/
│
├── app/
│   ├── main.py
│   ├── config.py
│   ├── database.py
│   ├── models.py
│   │
│   ├── routes/
│   │   ├── pages.py
│   │   ├── auth_x.py
│   │   ├── auth_youtube.py
│   │   └── jobs.py
│   │
│   ├── services/
│   │   ├── instagram_downloader.py
│   │   ├── caption_service.py
│   │   ├── media_validator.py
│   │   ├── x_publisher.py
│   │   ├── youtube_publisher.py
│   │   └── cleanup_service.py
│   │
│   ├── templates/
│   │   └── index.html
│   │
│   └── static/
│       ├── css/
│       │   └── style.css
│       └── js/
│           └── app.js
│
├── data/
│   └── app.db
│
├── tests/
│   ├── test_downloader.py
│   ├── test_caption.py
│   ├── test_cleanup.py
│   └── test_jobs.py
│
├── .env
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
└── run.py

Keep secrets, token files, database and temporary files out of Git.

Create the virtual environment before installing packages.

---

## 4. Environment Variables

Create .env.example:

APP_HOST=127.0.0.1
APP_PORT=8000
SESSION_SECRET_KEY=

GROQ_API_KEY=
GROQ_MODEL=openai/gpt-oss-20b

X_CLIENT_ID=
X_CLIENT_SECRET=
X_REDIRECT_URI=http://127.0.0.1:8000/auth/x/callback

YOUTUBE_CLIENT_SECRETS_FILE=client_secrets.json
YOUTUBE_REDIRECT_URI=http://127.0.0.1:8000/auth/youtube/callback

TOKEN_ENCRYPTION_KEY=

Do not hardcode API keys, OAuth credentials, or tokens.

Generate secure session and Fernet encryption keys.

Store OAuth tokens encrypted in the local SQLite database.

Never expose tokens or API secrets to frontend JavaScript.

---

## 5. Database Design

Use SQLite and SQLAlchemy.

Create a jobs table containing:

- id
- source_url
- source_platform
- original_caption
- original_title
- source_username
- generated_x_caption
- generated_youtube_title
- generated_youtube_description
- status
- x_status
- youtube_status
- x_post_id
- youtube_video_id
- x_post_url
- youtube_video_url
- error_message
- created_at
- updated_at
- completed_at

Create a connected_accounts table containing:

- id
- platform
- platform_user_id
- username_or_channel_name
- encrypted_access_token
- encrypted_refresh_token
- token_expiry
- connected_at

Save only publishing metadata and OAuth information.

NEVER save the downloaded MP4 in SQLite or the permanent project directory.

Use separate publishing statuses for X and YouTube.

A successful publishing operation must not be repeated when retrying the failed destination.

---

## 6. Local Web Interface

Create a clean, simple dashboard.

The homepage must contain:

### Account Connection

Two separate account cards:

X Account
- Connect X button
- Connected / Not Connected status
- Display connected X username
- Disconnect button

YouTube Account
- Connect YouTube button
- Connected / Not Connected status
- Display connected channel name when available
- Disconnect button

### Instagram URL Form

Provide:

Instagram Reel URL:
[ Paste Instagram URL here ]

Optional instructions:
[ Enter any optional caption instructions ]

YouTube visibility:
[ Private / Unlisted / Public ]

Default: Private.

Explain clearly that X posts are published publicly, while YouTube visibility follows the selected setting.

Main button:

[ DOWNLOAD & PUBLISH ]

Only permit submission when both accounts are connected.

On submission:
- Disable the button to prevent accidental duplicate jobs.
- Display a progress section.
- Do not require the user to perform separate X and YouTube uploads.

### Progress Interface

Display these steps:

1. Validating Instagram URL
2. Downloading video
3. Extracting original caption
4. Generating AI caption
5. Uploading video to X
6. Uploading video to YouTube
7. Cleaning temporary files
8. Completed

Display each platform's individual result.

For successful publishing, display:
- X post link
- YouTube video link

For failures, display the actual API error in a user-friendly way.

Poll a job-status endpoint every second.

Use no WebSocket infrastructure in Phase 1.

---

## 7. Instagram Downloader

Implement app/services/instagram_downloader.py.

Use the yt-dlp Python API.

Requirements:

- Accept supported Instagram Reel and single-video post URLs.
- Reject unsupported URLs.
- Do not accept arbitrary remote URLs.
- Download only media that is accessible and authorized for reuse.
- Use the best available video and audio quality.
- Merge separate video/audio streams where necessary.
- Prefer MP4 output.
- Use FFmpeg.
- Extract original caption and metadata.
- Extract uploader/creator username where available.
- Return the final downloaded video path and metadata.

Recommended download configuration:

format = bv*+ba/b
merge_output_format = mp4
noplaylist = True

Configure:
- no thumbnail sidecar
- no info.json sidecar
- no subtitles
- no description sidecar
- no playlist downloading

Create a unique temporary directory for each job.

All downloads and intermediate files must stay inside that directory.

Use the yt-dlp metadata returned by extraction.

Original caption extraction:

original_caption = info.get("description") or info.get("title") or ""

Do not invent an Instagram caption if extraction fails.

If the source is an image-only post or unsupported carousel:
- Do not try to upload it as a video.
- Display a clear unsupported-media error.

If Instagram requires authentication or blocks the permitted downloader:
- Return a clear failure.
- Do not bypass access restrictions.
- Provide a future extension point for the official Instagram Graph API or a locally supplied original MP4.

---

## 8. Video Validation

Implement app/services/media_validator.py.

Use FFprobe to inspect:

- file existence
- file size
- duration
- video codec
- audio codec
- width
- height
- aspect ratio
- container format

YouTube Shorts validation:

- Video must be square or vertical.
- Maximum duration for Shorts: 180 seconds.
- Do not silently crop the original video.
- Reject or clearly report unsupported dimensions/duration.

For social-platform compatibility:
- Ensure an appropriate MP4 container.
- Prefer H.264 video and AAC audio.
- Use FFmpeg conversion only when required.
- Preserve the highest practical quality.
- Never transcode unnecessarily.

Do not assume that merely naming a file .mp4 makes its codecs compatible.

Validate the video before publishing to either platform.

---

## 9. AI Caption Generation Using Groq

Implement app/services/caption_service.py.

Use:

from groq import Groq

Model:
openai/gpt-oss-20b

Input:
- Original Instagram caption
- Source username, if available
- Optional user instructions

The model should primarily rewrite and shorten the original Instagram caption.

Do not generate captions that describe video scenes it has not analyzed.

Caption requirements:

- Extremely short.
- Prefer one simple sentence or phrase.
- Emojis are allowed.
- Avoid unnecessary hashtags.
- Avoid generic introductions.
- Avoid lengthy promotional language.
- Preserve the original meaning.
- Do not invent facts.

Return structured JSON:

{
  "x_text": "One short caption 🚀",
  "youtube_title": "A short engaging title",
  "youtube_description": "A concise description."
}

Constraints:

- X text must be within the platform's character limit.
- YouTube title must not exceed 100 characters.
- YouTube description should be very short.
- Return valid JSON.
- Do not include explanations in the generated response.

Use JSON response formatting supported by Groq.

If the original caption is empty, use the optional user instructions.
If both are empty, request a useful caption from the user rather than inventing the content.

Keep the generated caption and original Instagram caption in SQLite.

---

## 10. X Video Upload

Implement app/services/x_publisher.py.

Use official X API v2.

Authentication:
OAuth 2.0 Authorization Code with PKCE.

Required scopes:

- tweet.read
- tweet.write
- users.read
- media.write
- offline.access

Implement OAuth state and PKCE verification.

Account verification:
GET https://api.x.com/2/users/me

Media upload:

POST https://api.x.com/2/media/upload

Implement the full chunked upload lifecycle:

1. INIT
2. APPEND
3. FINALIZE
4. STATUS

Use:
media_type = video/mp4
media_category = tweet_video

Read the local video file in chunks. Do not load the complete video into RAM.

Check X media-processing status until it succeeds or fails.

After processing succeeds, create the post:

POST https://api.x.com/2/tweets

Example payload:

{
  "text": "Short generated caption 🚀",
  "media": {
    "media_ids": ["MEDIA_ID"]
  }
}

Return:
- X post ID
- X post URL
- upload status

Use the connected account's OAuth token.

Handle expired tokens through refresh tokens.

Handle rate limits and transient API errors.

Do not claim a post succeeded until the API confirms it.

Never create a duplicate post during retry.

If a response is ambiguous because a network failure occurred after the post request, record the result as UNKNOWN and require verification before submitting again.

---

## 11. YouTube Shorts Upload

Implement app/services/youtube_publisher.py.

Use:
- google-api-python-client
- google-auth-oauthlib
- google-auth-httplib2

Use Google OAuth scopes:

https://www.googleapis.com/auth/youtube.upload
https://www.googleapis.com/auth/youtube.readonly

Implement the local OAuth callback:

/auth/youtube/callback

Use refresh tokens for subsequent authenticated requests.

Retrieve the connected channel information where authorized.

Use YouTube Data API v3:

videos.insert

Use resumable media upload.

Use the Google MediaFileUpload class with resumable=True.

Example metadata:

{
  "snippet": {
    "title": "Short generated title 🚀",
    "description": "Short generated description",
    "categoryId": "22"
  },
  "status": {
    "privacyStatus": "private"
  }
}

The privacy status must come from the user's selection in the dashboard.

Use Private by default for first testing.

Validate that the video qualifies for Shorts before upload.

Process the resumable upload in chunks.

Handle network failures with retries and backoff.

Store the returned YouTube video ID.

Generate:
https://www.youtube.com/watch?v=VIDEO_ID

Display this URL in the dashboard.

Do not report successful publication before YouTube accepts the upload.

---

## 12. One-Click Publishing Pipeline

Implement a job-processing service.

The complete execution order must be:

1. Receive Instagram URL.
2. Validate URL and both account connections.
3. Create unique job ID.
4. Mark status RECEIVED.
5. Create unique TemporaryDirectory.
6. Download video using yt-dlp.
7. Extract Instagram caption and creator metadata.
8. Validate the video using FFprobe.
9. Generate short platform captions using Groq.
10. Upload video to X.
11. Save X result and post ID.
12. Upload the same video to YouTube.
13. Save YouTube result and video ID.
14. Close all video readers and subprocesses.
15. Delete the temporary directory.
16. Update the final job status.
17. Return the results to the dashboard.

For this local MVP, use one in-process job processor or one async lock to prevent overlapping submissions.

Do not build a distributed queue yet.

---

## 13. Mandatory Video Cleanup

This is a critical requirement.

The downloaded video must never remain in permanent project storage.

Use Python:

tempfile.TemporaryDirectory()

Create one unique directory for each job.

Place every file inside it:

- original downloaded MP4
- WebM/MKV intermediates
- partial downloads
- FFmpeg output
- remuxed files
- temporary conversion files

Wait until all publishing operations have stopped accessing the video.

Use a try/finally structure.

In the finally block:

- close open file handles
- wait for FFmpeg to terminate
- remove the complete temporary directory
- verify that the directory no longer exists

Cleanup must happen:
- after complete success
- after partial success
- after API failure
- after downloader failure
- after unexpected exceptions

If one upload fails, cleanup the video anyway.

When retrying, download the source again and retry only the failed destination.

Create a startup cleanup routine for abandoned temporary directories belonging to this application. Do not delete unrelated system files.

Never delete a file outside the application's own temporary directory.

Retain metadata and publishing history, not the MP4.

---

## 14. Job States

Use these states:

RECEIVED
DOWNLOADING
EXTRACTING_METADATA
VALIDATING_VIDEO
GENERATING_CAPTION
UPLOADING_X
UPLOADING_YOUTUBE
CLEANUP
SUCCESS
PARTIAL_SUCCESS
FAILED

Maintain independent states:

x_status:
PENDING / PROCESSING / SUCCESS / FAILED / UNKNOWN

youtube_status:
PENDING / PROCESSING / SUCCESS / FAILED / UNKNOWN

If X succeeds and YouTube fails:
- Keep X as SUCCESS.
- Keep YouTube as FAILED.
- Do not post to X again when retrying.
- On retry, download the video again and only retry YouTube.
- Delete the temporary file again when the retry finishes.

---

## 15. Security Requirements

- Bind the server only to 127.0.0.1.
- Never expose credentials through frontend JavaScript.
- Encrypt stored OAuth tokens.
- Validate OAuth state.
- Implement PKCE for X.
- Protect OAuth callbacks.
- Do not log access tokens or secrets.
- Validate every submitted URL and host.
- Do not accept arbitrary filesystem paths.
- Do not allow arbitrary remote URL downloads.
- Do not store downloaded video files permanently.
- Add .env, token files, SQLite database, secrets and temp folders to .gitignore.

---

## 16. Testing Requirements

Create automated tests with mocks.

Test:

1. Instagram URL validation.
2. Unsupported URL rejection.
3. Downloader metadata extraction.
4. Missing Instagram caption.
5. Groq JSON parsing.
6. Invalid video rejection.
7. Shorts aspect-ratio and duration validation.
8. X API failure.
9. YouTube API failure.
10. X success + YouTube failure.
11. Retry without duplicate X publishing.
12. Temporary directory deletion after success.
13. Temporary directory deletion after failure.
14. OAuth state verification.
15. Prevention of overlapping submissions.

Do not run real uploads during automated tests.

For live testing, use actual user credentials and videos the user owns.

---

## 17. README and Local Setup

Write a detailed README.

Explain:

- Python installation
- FFmpeg installation
- Virtual environment creation
- Installing dependencies
- Groq API key configuration
- X Developer App configuration
- Google Cloud OAuth configuration
- Environment file setup
- Database initialization
- Starting the application
- Connecting both accounts
- Testing the first Reel

Provide Linux commands:

python3 -m venv .venv

source .venv/bin/activate

pip install -r requirements.txt

uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

Application:
http://127.0.0.1:8000

Also explain how to deactivate the virtual environment:

deactivate

---

## 18. Development Instructions for Antigravity

Do not immediately generate the entire application in one giant file.

Follow this order:

PHASE 1.1:
Project structure, venv, configuration, SQLite and FastAPI homepage.

PHASE 1.2:
X OAuth connection and account verification.

PHASE 1.3:
YouTube OAuth connection and account verification.

PHASE 1.4:
Instagram downloader and original caption extraction.

PHASE 1.5:
FFmpeg validation and temporary-file handling.

PHASE 1.6:
Groq GPT-OSS caption generation.

PHASE 1.7:
X video upload and post creation.

PHASE 1.8:
YouTube resumable Shorts upload.

PHASE 1.9:
Connect all modules into one-click publishing.

PHASE 1.10:
Test failures, partial success, duplicate protection and deletion.

At every stage:

- Run the application.
- Test the relevant module.
- Fix errors.
- Keep the architecture modular.
- Update README.
- Do not replace working code unnecessarily.
- Do not use mock implementations for actual API integrations.
- Use mocks only in automated tests.
- Ask me for API credentials when required, never fabricate them.

Do not start Phase 2 or production deployment.

## FINAL ACCEPTANCE CRITERIA

Phase 1 is complete only when:

1. I can open the local dashboard.
2. I can connect my real X account.
3. I can connect my real YouTube channel.
4. I can paste an authorized Instagram Reel URL.
5. It downloads the video in the best available quality.
6. It extracts the original Instagram caption.
7. Groq produces a very short caption.
8. The same video is successfully published to X and YouTube.
9. Both published links are displayed.
10. The original and intermediate video files are deleted.
11. Publishing history remains in SQLite.
12. Partial failures can be retried without duplicating successful posts.

Build only Phase 1. Make it actually work on my local machine.
