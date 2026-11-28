from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from app.config import settings

DATABASE_URL = f"sqlite:///{settings.DB_PATH}"

# For SQLite, check_same_thread=False allows multi-threaded access in FastAPI
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    Base.metadata.create_all(bind=engine)
    
    # Auto-migrate new columns if they do not exist
    with engine.connect() as conn:
        try:
            result = conn.execute(text("PRAGMA table_info(jobs);"))
            existing_cols = {row[1] for row in result.fetchall()}
            
            new_columns = [
                ("facebook_status", "VARCHAR(20) DEFAULT 'PENDING' NOT NULL"),
                ("facebook_post_id", "VARCHAR(100)"),
                ("facebook_post_url", "VARCHAR(500)"),
                ("generated_facebook_caption", "TEXT"),
                ("scheduled_for", "DATETIME"),
                ("queue_reason", "VARCHAR(200)")
            ]
            for col_name, col_type in new_columns:
                if col_name not in existing_cols:
                    conn.execute(text(f"ALTER TABLE jobs ADD COLUMN {col_name} {col_type};"))
                    conn.commit()
        except Exception:
            pass

