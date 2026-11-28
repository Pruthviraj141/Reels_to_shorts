from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.config import settings
from app.database import init_db
from app.services.cleanup_service import startup_cleanup_abandoned
from app.services.scheduler import start_scheduler, stop_scheduler
from app.routes.pages import router as pages_router
from app.routes.auth_x import router as auth_x_router
from app.routes.auth_youtube import router as auth_youtube_router
from app.routes.auth_facebook import router as auth_facebook_router
from app.routes.jobs import router as jobs_router
from app.routes.api_v1 import router as api_v1_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup actions
    init_db()
    startup_cleanup_abandoned()
    start_scheduler()
    yield
    # Shutdown actions
    stop_scheduler()
    startup_cleanup_abandoned()

app = FastAPI(
    title="LocalCrossPoster",
    description="Local Instagram Reel cross-posting MVP for YouTube Shorts and Facebook Reels",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

static_path = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(static_path)), name="static")

app.include_router(pages_router)
app.include_router(auth_x_router)
app.include_router(auth_youtube_router)
app.include_router(auth_facebook_router)
app.include_router(jobs_router)
app.include_router(api_v1_router)

