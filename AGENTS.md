# LocalCrossPoster - Agent Guidelines & Skills Map

This repository houses **Phase 1** of **LocalCrossPoster**: a local MVP that downloads permitted Instagram Reels using `yt-dlp` and cross-posts them to **X (Twitter)** and **YouTube Shorts** with AI-generated captions via Groq (`openai/gpt-oss-20b`).

## Installed Skills Reference (`.agents/skills/`)

The following specialized skills have been installed from the **Skill Issue** ecosystem and must be actively consulted during implementation:

| Skill | Directory | Core Purpose & Phase Usage |
| :--- | :--- | :--- |
| **`ffmpeg-skill`** | `.agents/skills/ffmpeg-skill/` | **Phase 1.5 & Media Validation**: FFprobe inspection (aspect ratio, duration <= 180s, codecs, dimensions), FFmpeg container normalization (H.264/AAC), and process lifecycle termination. |
| **`auth-implementation-patterns`** | `.agents/skills/auth-implementation-patterns/` | **Phase 1.2 & 1.3**: OAuth 2.0 PKCE flow for X API v2, Google OAuth 2.0 for YouTube Data API v3, state verification, token refresh handling, and Fernet token encryption in SQLite. |
| **`python-resource-management`** | `.agents/skills/python-resource-management/` | **Phase 1.5, 1.9 & 1.10 (Cleanup)**: Context managers for `tempfile.TemporaryDirectory()`, guaranteed cleanup in `try...finally` blocks, closing open file descriptors, zero leak of downloaded videos. |
| **`python-testing-patterns`** | `.agents/skills/python-testing-patterns/` | **Phase 1.10 & Automated Testing**: Comprehensive `pytest` test suite with mocks (`unittest.mock`), testing all 15 acceptance criteria without executing live API network calls. |
| **`api-design-principles`** | `.agents/skills/api-design-principles/` | **Phase 1.1 & Routes**: FastAPI modular route design (`/routes/auth_x.py`, `/routes/auth_youtube.py`, `/routes/jobs.py`, `/routes/pages.py`), structured schemas, and job status polling (`/jobs/{id}/status`). |
| **`python-error-handling`** | `.agents/skills/python-error-handling/` | **Phase 1.9 & 1.10**: Resilient error handling, partial failure isolation (e.g. X succeeds, YouTube fails without duplicate re-posts on retry), explicit error logging without credential leakage. |
| **`python-type-safety`** | `.agents/skills/python-type-safety/` | **Pydantic Models & Settings**: Strict type annotations for FastAPI request/response models and settings configuration (`pydantic-settings`). |
| **`ig-caption` & `ig-reel`** | `.agents/skills/ig-caption/`, `.agents/skills/ig-reel/` | **Phase 1.4 & 1.6**: Understanding Instagram Reel caption formats, hashtags, hook structures, and sanitization before feeding into Groq. |
| **`x-marketing`** | `.agents/skills/x-marketing/` | **Phase 1.6 & 1.7**: Structuring high-impact, punchy X post copy adhering strictly to X's character limit and formatting standards. |

---

## Skill Issue MCP Integration

This project is connected to the **Skill Issue** MCP server at:
`https://skill-issue.in/api/mcp`

Use this MCP server whenever additional skills, niche tools, or skill recommendations are required during project expansion.

---

## Phase Execution Checklist

When instructed to begin building, strictly adhere to the phases outlined in `phase1.md`:
- **Phase 1.1**: Project setup, venv, FastAPI foundation, SQLite + SQLAlchemy models, Jinja2 dashboard UI.
- **Phase 1.2**: X OAuth 2.0 PKCE authorization, callback, account verification (`GET /2/users/me`), Fernet encrypted token persistence.
- **Phase 1.3**: Google OAuth 2.0 callback, YouTube channel verification, token refresh handling.
- **Phase 1.4**: `yt-dlp` Instagram video download & caption/creator metadata extraction into a per-job temporary folder.
- **Phase 1.5**: `FFprobe` media inspection, 9:16 vertical / square Shorts duration validation (<= 180s), mandatory cleanup architecture.
- **Phase 1.6**: Groq SDK (`openai/gpt-oss-20b`) structured JSON caption generation (`x_text`, `youtube_title`, `youtube_description`).
- **Phase 1.7**: X API v2 chunked video upload (INIT, APPEND, FINALIZE, STATUS) and tweet publication (`POST /2/tweets`).
- **Phase 1.8**: YouTube Data API v3 resumable chunked video upload (`videos.insert`) with user-selected privacy (Private by default).
- **Phase 1.9**: One-click orchestration pipeline (in-process job worker, lock against overlapping submissions, job status polling).
- **Phase 1.10**: Failure handling, retry without duplicate posting, complete test coverage with mocks in `tests/`.

