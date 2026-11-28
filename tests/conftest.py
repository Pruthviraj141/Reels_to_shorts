import tempfile
from pathlib import Path
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.database import Base, get_db
import app.services.orchestrator as orchestrator_module
from app.main import app
from app.config import settings

@pytest.fixture(autouse=True)
def clean_facebook_settings(monkeypatch):
    monkeypatch.setattr(settings, "FACEBOOK_PAGE_ID", None)
    monkeypatch.setattr(settings, "FACEBOOK_PAGE_ACCESS_TOKEN", None)

@pytest.fixture
def test_db_path(tmp_path):
    return tmp_path / "test.db"

@pytest.fixture
def engine(test_db_path):
    engine = create_engine(f"sqlite:///{test_db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def db_session(engine):
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    # Patch orchestrator's SessionLocal to use the test database
    orig_session_local = orchestrator_module.SessionLocal
    orchestrator_module.SessionLocal = TestingSessionLocal
    try:
        yield session
    finally:
        session.close()
        orchestrator_module.SessionLocal = orig_session_local

@pytest.fixture
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
