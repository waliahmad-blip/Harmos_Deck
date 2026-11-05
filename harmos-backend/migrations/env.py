# -*- coding: utf-8 -*-
"""Alembic Env Configuration"""
from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context
from harmos.database import Base
from harmos.models import *  # noqa: F401,F403

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Prefer the application's own settings so migrations always target the same
# database the gateway serves (HARMOS_DB_URL env var overrides everything).
import os
from harmos.config import settings

_url = os.environ.get("HARMOS_DB_URL") or (
    ("sqlite:///" + settings.SQLITE_PATH) if settings.USE_SQLITE else settings.DATABASE_URL_SYNC
)
config.set_main_option("sqlalchemy.url", _url)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(config.get_section(config.config_ini_section, {}), prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        if connection.dialect.name == "sqlite":
            # This module imports harmos.database, so the FK pragma would arrive with any
            # engine routed through its factory — and batch_alter_table drops and recreates
            # tables, which FK enforcement breaks mid-rebuild. Stated here rather than left
            # to chance. Must precede context.configure: the pragma no-ops inside a transaction.
            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
        # begin_transaction() is a no-op for SQLite ("assume non-transactional DDL"), so
        # the version stamp lands in an implicit transaction that connection.close() throws
        # away: the tables appear, alembic_version stays empty, and a later upgrade replays
        # from 0001. Committing here is what makes `alembic upgrade head` build a database.
        connection.commit()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()