# ReelBridge / LocalCrossPoster

A personal video publishing workflow with a FastAPI backend and an Android client built with React and Capacitor. It processes Instagram Reel links and publishes authorized videos to connected YouTube Shorts or Facebook Page accounts using generated captions. Only use videos you own or have permission to republish.

---

## Current features

- **Android client**: accepts shared Reel links and lets the user choose a destination, manage connected accounts, and track or retry publishing jobs.
- **Facebook Page Reels**: the backend supports Facebook publishing alongside YouTube Shorts.
- **Background job queue**: scheduling, status tracking and retry handling are managed by the backend.

- **X (Twitter) OAuth 2.0 PKCE**: Connect your X account securely; tokens are encrypted at rest with Fernet in local SQLite.
- **YouTube Google OAuth 2.0**: Connect your YouTube channel and upload vertical/square videos directly via resumable upload.
- **Instagram Downloader**: Downloads public/permitted Reels via `yt-dlp` in MP4 format.
- **FFmpeg & FFprobe Media Validation**: Enforces $\le 180$s duration and vertical/square aspect ratio ($9:16$ / $1:1$); normalizes to H.264/AAC MP4 if needed.
- **Groq AI Captions (`openai/gpt-oss-20b`)**: Automatically generates ultra-short, punchy captions and titles formatted as structured JSON.
- **Guaranteed Cleanup Architecture**: All temporary videos and intermediates are stored in an isolated per-job temporary directory and deleted immediately upon pipeline completion (even upon errors).
- **Retry Without Duplication**: Retries only failed destinations without re-posting to successful ones.

---

## Prerequisites

1. **Python 3.11+** (Tested on Python 3.12)
2. **FFmpeg & FFprobe**: Installed and available in your `PATH`
3. **Cloudflare Tunnel (`cloudflared`)**: Pre-installed on Fedora for HTTPS OAuth callback testing
4. **Groq API Key**: For caption generation

---

## Local Setup

### 1. Virtual Environment & Dependencies

```bash
# Create virtual environment with Python 3.12
python3.12 -m venv .venv

# Activate virtual environment
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Environment Configuration

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

Edit `.env` and fill in your keys:
- `SESSION_SECRET_KEY`: Random 32-byte secret (pre-generated)
- `TOKEN_ENCRYPTION_KEY`: Fernet encryption key (pre-generated)
- `GROQ_API_KEY`: Your Groq API key from [Groq Console](https://console.groq.com/)
- `X_CLIENT_ID` & `X_CLIENT_SECRET`: From X Developer Portal
- `X_REDIRECT_URI`: `http://127.0.0.1:8000/auth/x/callback` (or your Cloudflare tunnel HTTPS URL)
- `YOUTUBE_CLIENT_SECRETS_FILE`: Path to your downloaded `client_secrets.json` from Google Cloud Console

---

## Legacy X OAuth setup

The earlier local workflow included X integration. The current Android destination screen uses YouTube and Facebook. The following X-specific setup applies to that earlier integration.

X (Twitter) OAuth 2.0 requires an exact HTTPS callback matching your developer portal settings. You can use Cloudflare Quick Tunnel to expose your local server securely without deploying:

### Step 1: Start your local FastAPI application

```bash
# Terminal 1
source .venv/bin/activate
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Verify in your browser: `http://127.0.0.1:8000`

### Step 2: Start Cloudflare Tunnel

```bash
# Terminal 2
cloudflared tunnel --url http://127.0.0.1:8000
```

`cloudflared` will print a public URL:
```text
https://<random-name>.trycloudflare.com
```

### Step 3: Configure X Developer Portal

1. Go to **X Developer Portal** → Your Project App → **User authentication settings**.
2. Set:
   - **App Permissions**: `Read and write`
   - **Type of App**: `Web App, Automated App or Bot`
   - **Callback URI / Redirect URL**: `https://<random-name>.trycloudflare.com/auth/x/callback`
   - **Website URL**: `https://<random-name>.trycloudflare.com`
3. Save settings and copy your `Client ID` and `Client Secret`.

### Step 4: Update `.env` & Restart FastAPI

Update in `.env`:
```env
X_CLIENT_ID=your_client_id
X_CLIENT_SECRET=your_client_secret
X_REDIRECT_URI=https://<random-name>.trycloudflare.com/auth/x/callback
```
Restart Terminal 1.

---

## Google Cloud Console for YouTube Data API v3

1. Go to [Google Cloud Console](https://console.cloud.google.com/).
2. Enable the **YouTube Data API v3**.
3. Configure the **OAuth Consent Screen** (User type: External, add yourself as a Test User).
4. Go to **Credentials** → **Create Credentials** → **OAuth client ID** (Application type: `Web application`).
5. Add Authorized redirect URI:
   `http://127.0.0.1:8000/auth/youtube/callback`
6. Download the client secrets JSON and save it as `client_secrets.json` in the project root.

---

## Running the Application

```bash
python run.py
```
Or:
```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open your browser at `http://127.0.0.1:8000`.

---

## Running Automated Tests

Run the pytest suite:

```bash
.venv/bin/pytest -v
```

---

## Android client

The `mobile-app/` folder contains the React and Capacitor client. Configure both the backend and the API base URL in the client settings before connecting accounts or submitting jobs.

```bash
cd mobile-app
npm install
npm run dev
```

See [the mobile app design notes](app.md) for the Android share-sheet workflow. The backend handles video processing and publishing; the app is an API client. Use this as a personal development instance; the mobile API is not designed as a publicly exposed multi-user service.

---

## Deactivating Virtual Environment

When finished working, simply run:
```bash
deactivate
```

