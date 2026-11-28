from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from pathlib import Path

from app.database import get_db
from app.models import ConnectedAccount, Job

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))

@router.get("/", response_class=HTMLResponse)
def index_page(request: Request, db: Session = Depends(get_db)):
    x_account = db.query(ConnectedAccount).filter_by(platform="x").first()
    youtube_account = db.query(ConnectedAccount).filter_by(platform="youtube").first()
    facebook_account = db.query(ConnectedAccount).filter_by(platform="facebook").first()
    
    from app.config import settings
    fb_connected = bool(facebook_account or (settings.FACEBOOK_PAGE_ID and settings.FACEBOOK_PAGE_ACCESS_TOKEN))
    fb_display_name = facebook_account.username_or_channel_name if facebook_account else ("Connected Page" if fb_connected else None)

    recent_jobs = db.query(Job).order_by(Job.created_at.desc()).limit(10).all()

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "x_account": x_account,
            "youtube_account": youtube_account,
            "facebook_account": facebook_account,
            "fb_connected": fb_connected,
            "fb_display_name": fb_display_name,
            "any_connected": bool(x_account or youtube_account or fb_connected),
            "recent_jobs": recent_jobs,
        }
    )

