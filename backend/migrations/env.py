"""Alembic environment using the same secret database setting as FastAPI."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

import app.models  # noqa: F401 - import model metadata for Alembic.
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import (
    DatabaseNotConfigured,
    database_engine_config,
    normalize_database_url,
)

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata
settings = get_settings()
if settings.database_url:
    safe_url = normalize_database_url(settings.database_url.get_secret_value())
    config.set_main_option("sqlalchemy.url", safe_url.replace("%", "%%"))
else:
    raise DatabaseNotConfigured("Set DATABASE_URL in backend/.env before running migrations")


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        render_as_batch=False,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    raw_url = settings.database_url.get_secret_value() if settings.database_url else ""
    url, connect_args = database_engine_config(raw_url)
    connectable = create_engine(
        url,
        poolclass=pool.NullPool,
        hide_parameters=True,
        connect_args=connect_args,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            render_as_batch=False,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
