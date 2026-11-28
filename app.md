
# PROJECT: REELBRIDGE ANDROID APP

We already have a working Python backend for Instagram Reel cross-posting.

The backend currently supports:
- Instagram video downloading using yt-dlp.
- Video validation through FFprobe and FFmpeg.
- Groq GPT-OSS caption generation.
- YouTube Shorts publishing.
- Facebook Page Reels publishing.
- Background scheduling and quota handling.
- Job status and retry handling.
- Temporary video cleanup.

We are now building ONLY the Android mobile application.

## 1. Architecture

Use the exact frontend architecture from our existing BookMyMark project.

GitHub reference:

/mnt/projects/SignVision/bookmymark

Technologies:
- React 19
- TypeScript
- Vite
- Capacitor
- Native Android Java/Kotlin
- Android Studio / Gradle

Do not rewrite the existing Python backend.

Do not implement video downloading or publishing in Android.

Android is only the user interface and API client.

## 2. Reuse BookMyMark's Android Architecture

Study these existing files:

- MainActivity.java
- ShareReceiverActivity.kt
- NativeBridgePlugin.kt
- AndroidManifest.xml

Reuse their architecture and native Android integration patterns.

Do not copy bookmark-specific code.

Remove:
- Supabase bookmark operations.
- Bookmark categories.
- Bookmark search.
- Bookmark AI categorization.
- Cloudflare Worker bookmark enrichment.

Our new app will communicate with the existing Python backend.

## 3. Android Share Intent

Register the native Android share receiver.

Support:

Intent.ACTION_SEND

MIME types:
- text/plain
- text/*

Extract:
- Intent.EXTRA_TEXT
- Shared Instagram URL
- Original caption/shared text, when available.

Validate that the URL belongs to Instagram.

Use a native ShareReceiverActivity.

When a Reel URL is received:

1. Extract the URL.
2. Extract the shared text.
3. Save the pending share payload using SharedPreferences.
4. Launch MainActivity.
5. Forward the shared payload to React through a Capacitor native plugin.
6. Navigate React to the destination-selection screen.

Support both cold-start and warm-start sharing.

Do not immediately finish the activity after receiving the link without giving the user destination choices.

Do not download videos inside Android.

## 4. Destination Selection Screen

When Instagram shares a Reel, show:

"Where do you want to publish?"

Two destination cards:

1. YouTube Shorts
2. Facebook Reels

Use platform logos.

When the user selects YouTube Shorts, submit a job with destination="youtube".

When the user selects Facebook Reels, submit a job with destination="facebook".

Initially, one destination is selected per job.

Display connected-account status before enabling the corresponding destination.

## 5. Backend Integration

Configure an API base URL.

The API URL must be configurable because the backend will be deployed on AWS EC2.

Create a reusable API service.

POST /api/v1/jobs

Request:

{
  "source_url": "INSTAGRAM_URL",
  "source_platform": "instagram",
  "destination": "youtube",
  "shared_text": "ORIGINAL_CAPTION"
}

For Facebook, use:

"destination": "facebook"

The backend responds with job_id and status.

Implement:

GET /api/v1/accounts

GET /api/v1/jobs

GET /api/v1/jobs/{job_id}

POST /api/v1/jobs/{job_id}/retry

Do not invent these backend endpoints as already existing. Coordinate their implementation with the backend developer and document the API contract.

## 6. Queue and Job Status UI

After submitting a job:

- Show job ID.
- Show selected platform.
- Show queued/processing/success/failed state.
- Display scheduled time when provided.
- Poll the job-status endpoint every few seconds.
- Display YouTube video link or Facebook Reel link on success.
- Display backend error on failure.
- Provide Retry only for eligible failures.

Prevent accidental duplicate submissions.

The backend remains the source of truth for job status.

## 7. Application Screens

Create:

1. Home / Queue screen.
2. Destination selection screen.
3. Publishing history screen.
4. Settings screen.

Settings should contain:
- Backend API URL.
- Backend connection status.
- YouTube connection status.
- Facebook Page connection status.

Do not implement Google or Meta OAuth inside Android in this phase. The backend already owns those connections.

## 8. Security

- Do not embed Facebook Page access tokens.
- Do not embed YouTube refresh tokens.
- Do not embed Groq keys.
- Do not embed backend administrative credentials.
- Use authenticated requests to the backend.
- Protect the local pending-share data.
- Store user session credentials using Android Keystore-backed secure storage.

## 9. Build Process

Start with:

- Creating the React application.
- Installing Capacitor.
- Adding Android platform.
- Registering ShareReceiverActivity.
- Implementing the NativeBridgePlugin.
- Testing URL extraction from Instagram.
- Showing destination selection.
- Sending one job to the backend.
- Displaying queue status.
- Building and installing the APK.

Use the existing BookMyMark repository as an architectural reference.

Do not modify BookMyMark itself.

Do not begin production backend work.

First make the Android application correctly receive an Instagram shared URL and display the two destination options.

Then integrate the existing EC2 API.
