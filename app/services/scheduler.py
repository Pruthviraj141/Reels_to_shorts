import asyncio
import logging
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Job, JobStatus
from app.services.orchestrator import execute_job_pipeline, is_pipeline_busy

logger = logging.getLogger(__name__)

_scheduler_task: asyncio.Task | None = None
_stop_event: asyncio.Event | None = None

def _get_stop_event() -> asyncio.Event:
    global _stop_event
    if _stop_event is None:
        _stop_event = asyncio.Event()
    return _stop_event

async def _scheduler_loop():
    logger.info("LocalCrossPoster Queue Scheduler background worker started.")
    stop_ev = _get_stop_event()
    while not stop_ev.is_set():
        try:
            if not is_pipeline_busy():
                db: Session = SessionLocal()
                try:
                    now = datetime.now(timezone.utc)
                    queued_job = db.query(Job).filter(
                        Job.status == JobStatus.QUEUED,
                        (Job.scheduled_for == None) | (Job.scheduled_for <= now)  # noqa: E711
                    ).order_by(Job.created_at.asc()).first()

                    if queued_job:
                        logger.info(f"Scheduler picking up queued job {queued_job.id} (scheduled for: {queued_job.scheduled_for})")
                        # Run pipeline in background
                        asyncio.create_task(execute_job_pipeline(queued_job.id))
                finally:
                    db.close()
        except Exception as e:
            logger.error(f"Error in scheduler loop: {e}")

        # Check frequently (every 3 seconds) for quick queue pickup
        try:
            await asyncio.wait_for(stop_ev.wait(), timeout=3.0)
        except asyncio.TimeoutError:
            pass

def start_scheduler():
    global _scheduler_task, _stop_event
    _stop_event = asyncio.Event()
    if _scheduler_task is None or _scheduler_task.done():
        _scheduler_task = asyncio.create_task(_scheduler_loop())

def stop_scheduler():
    global _scheduler_task, _stop_event
    if _stop_event:
        _stop_event.set()
    if _scheduler_task and not _scheduler_task.done():
        _scheduler_task.cancel()


