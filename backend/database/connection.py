"""
backend/database/connection.py
Engine y sesión SQLAlchemy para PostgreSQL (Supabase).
"""

import logging
import os
import time
from contextlib import contextmanager
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker, Session
from dotenv import load_dotenv

log = logging.getLogger("DistriBotDB")

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "")
DB_POOL_SIZE    = int(os.getenv("DB_POOL_SIZE",    "5"))
DB_MAX_OVERFLOW = int(os.getenv("DB_MAX_OVERFLOW", "10"))

# SQLite no soporta pool_size ni max_overflow (usado en tests)
if DATABASE_URL.startswith("sqlite"):
    _engine_kwargs: dict = {"connect_args": {"check_same_thread": False}}
else:
    _engine_kwargs = {
        "pool_pre_ping":  True,
        "pool_size":      DB_POOL_SIZE,
        "max_overflow":   DB_MAX_OVERFLOW,
    }

engine = create_engine(DATABASE_URL or "sqlite:///:memory:", **_engine_kwargs)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


@contextmanager
def db_session():
    """Context manager para servicios: cierra la sesión automáticamente.

    Uso:
        with db_session() as db:
            db.query(...)
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_db_dep():
    """FastAPI Depends generator — cierra la sesión automáticamente al salir del request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_db() -> Session:
    """Retorna una sesión directamente — para uso en scripts y servicios que manejan cierre manual."""
    return SessionLocal()


def init_db(max_retries: int = 5, delay: int = 3):
    """Crea tablas nuevas que no existen. Reintenta la conexión si la DB no está disponible al arrancar."""
    from backend.database.models import Base

    for attempt in range(1, max_retries + 1):
        try:
            Base.metadata.create_all(bind=engine, checkfirst=True)
            log.info("Conexión a DB establecida correctamente.")
            return
        except OperationalError as e:
            if attempt < max_retries:
                log.warning(f"DB no disponible (intento {attempt}/{max_retries}), reintentando en {delay}s... {e}")
                time.sleep(delay)
            else:
                log.error(f"No se pudo conectar a la DB tras {max_retries} intentos.")
                raise
