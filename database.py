import os

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# FOCUSFLOW_DB elige otro archivo (p. ej. focusflow_demo.db para la demo).
SQLALCHEMY_DATABASE_URL = f"sqlite:///./{os.getenv('FOCUSFLOW_DB', 'focusflow.db')}"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},  # necesario para SQLite con FastAPI
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()