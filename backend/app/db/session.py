"""Explicit PostgreSQL engine and per-request SQLAlchemy session management."""

from collections.abc import Generator
from functools import lru_cache
from urllib.parse import unquote

from fastapi import HTTPException
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


class DatabaseNotConfigured(RuntimeError):
    """Raised when an operation needs PostgreSQL but DATABASE_URL is empty."""


def normalize_database_url(value: str) -> str:
    url = make_url(value)
    if url.drivername in {
        "postgres",
        "postgresql",
        "postgresql+pg8000",
        "postgresql+psycopg",
        "postgresql+psycopg2",
    }:
        return url.set(drivername="postgresql+pg8000").render_as_string(hide_password=False)
    raise ValueError("DATABASE_URL must use PostgreSQL")


def database_engine_config(value: str) -> tuple[str, dict[str, object]]:
    """Prepare a bounded pg8000 URL and verified TLS for remote PostgreSQL hosts."""
    url = make_url(normalize_database_url(value))
    query = dict(url.query)
    sslmode = str(query.pop("sslmode", "")).lower()
    # pg8000 applies ``timeout`` to socket reads as well as connection setup.
    # Keep a minimum socket timeout so remote databases resuming after idle
    # periods do not cause submission requests to fail prematurely.
    connect_timeout = query.pop("connect_timeout", 30)
    socket_timeout = max(int(connect_timeout), 30)
    query.pop("prepare_threshold", None)
    local_hosts = {"localhost", "127.0.0.1", "::1"}
    remote = bool(url.host and unquote(url.host).lower() not in local_hosts)
    if remote and sslmode in {"disable", "allow", "prefer"}:
        raise ValueError("Remote PostgreSQL connections must use verified TLS")
    require_tls = remote or sslmode in {"require", "verify-ca", "verify-full"}
    normalized = url.set(query=query).render_as_string(hide_password=False)
    return normalized, {"timeout": socket_timeout, "ssl_context": require_tls}


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    raw_url = get_settings().database_url
    if not raw_url:
        raise DatabaseNotConfigured("PostgreSQL is not configured")
    url, connect_args = database_engine_config(raw_url.get_secret_value())
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=get_settings().database_pool_size,
        max_overflow=get_settings().database_pool_overflow,
        pool_timeout=get_settings().database_pool_timeout_seconds,
        pool_recycle=900,
        hide_parameters=True,
        connect_args=connect_args,
    )


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    try:
        factory = get_session_factory()
    except DatabaseNotConfigured as exc:
        raise HTTPException(status_code=503, detail="PostgreSQL is not configured") from exc
    db = factory()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def database_status() -> str:
    try:
        engine = get_engine()
    except DatabaseNotConfigured:
        return "not_configured"
    except Exception:
        return "unavailable"
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return "connected"
    except Exception:
        return "unavailable"


def dispose_database() -> None:
    get_session_factory.cache_clear()
    if get_engine.cache_info().currsize:
        get_engine().dispose()
    get_engine.cache_clear()
