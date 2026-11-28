import tempfile
from pathlib import Path
import pytest

from app.services.cleanup_service import temporary_job_directory, cleanup_directory

def test_temporary_directory_cleanup_after_success():
    created_path = None
    with temporary_job_directory("test_success_123") as temp_dir:
        created_path = temp_dir
        assert temp_dir.exists()
        # Create dummy file inside
        dummy = temp_dir / "video.mp4"
        dummy.write_bytes(b"test video")
        assert dummy.exists()

    # Verify completely deleted after exiting context
    assert not created_path.exists()

def test_temporary_directory_cleanup_after_exception():
    created_path = None
    try:
        with temporary_job_directory("test_failure_456") as temp_dir:
            created_path = temp_dir
            assert temp_dir.exists()
            dummy = temp_dir / "inter.mkv"
            dummy.write_bytes(b"partial work")
            raise RuntimeError("Simulated crash during upload")
    except RuntimeError:
        pass

    # Verify directory is deleted even after exception
    assert not created_path.exists()

def test_cleanup_prevents_unsafe_path_deletion():
    # Attempting to delete a directory outside the temporary folder prefix must fail safely
    unsafe_path = Path("/tmp")
    assert cleanup_directory(unsafe_path) is False

