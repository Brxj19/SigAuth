"""Async SQLAlchemy engine, session factory, and slow-query detection (OBS-05)."""

import time

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    pool_size=20,
    max_overflow=10,
    pool_pre_ping=True,
)

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """Declarative base for all SQLAlchemy models."""

    pass


sync_engine = engine.sync_engine


@event.listens_for(sync_engine, "before_cursor_execute")
def _before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    conn.info["query_start"] = time.monotonic()


@event.listens_for(sync_engine, "after_cursor_execute")
def _after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    start = conn.info.pop("query_start", None)
    if start is None:
        return
    duration_ms = round((time.monotonic() - start) * 1000, 1)
    if duration_ms >= settings.SLOW_QUERY_THRESHOLD_MS:
        from app.logging_config import get_logger

        logger = get_logger("db.slow_query")
        stmt_preview = (statement[:200] + "...") if len(statement) > 200 else statement
        logger.warning(
            "slow_query_detected",
            duration_ms=duration_ms,
            threshold_ms=settings.SLOW_QUERY_THRESHOLD_MS,
            statement=stmt_preview,
        )
