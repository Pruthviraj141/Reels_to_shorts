import os
import shutil
import tempfile
import logging
from pathlib import Path
from contextlib import contextmanager

logger = logging.getLogger(__name__)

TEMP_PREFIX = "local_crossposter_"

@contextmanager
def temporary_job_directory(job_id: str):
    """
    Context manager that allocates a dedicated, isolated temporary directory
    for a publishing job and guarantees total deletion upon exit.
    """
    dir_name = f"{TEMP_PREFIX}{job_id}_"
    temp_dir = tempfile.mkdtemp(prefix=dir_name)
    path = Path(temp_dir)
    logger.info(f"Created temporary working directory for job {job_id}: {path}")
    try:
        yield path
    finally:
        cleanup_directory(path)

def cleanup_directory(path: Path | str) -> bool:
    """
    Safely deletes a temporary directory and verifies complete removal.
    Ensures no deletions outside temporary boundaries.
    """
    p = Path(path).resolve()
    base_temp = Path(tempfile.gettempdir()).resolve()

    # Safety assertion: Must be inside OS tempdir and match our app prefix
    if not str(p).startswith(str(base_temp)) or TEMP_PREFIX not in p.name:
        logger.error(f"Refusing to delete unsafe directory path: {p}")
        return False

    if p.exists():
        try:
            shutil.rmtree(p, ignore_errors=False)
            logger.info(f"Successfully cleaned up temporary directory: {p}")
            return not p.exists()
        except Exception as e:
            logger.warning(f"Failed to remove directory on first try {p}: {e}. Retrying...")
            try:
                shutil.rmtree(p, ignore_errors=True)
                return not p.exists()
            except Exception as ex:
                logger.error(f"Permanent cleanup failure for {p}: {ex}")
                return False
    return True

def startup_cleanup_abandoned():
    """
    Cleans up any orphaned temporary directories from prior interrupted runs.
    """
    base_temp = Path(tempfile.gettempdir())
    for item in base_temp.glob(f"{TEMP_PREFIX}*"):
        if item.is_dir():
            logger.info(f"Cleaning abandoned temporary directory from prior run: {item}")
            cleanup_directory(item)

