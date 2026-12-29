"""Database session and async engine management using SQLAlchemy asyncpg."""

from collections.abc import AsyncGenerator
from typing import Any

try:
    from sqlalchemy.ext.asyncio import (
        AsyncSession,
        async_sessionmaker,
        create_async_engine,
    )
    from sqlalchemy.orm import DeclarativeBase

    class Base(DeclarativeBase):
        """Base declarative class for all SQLAlchemy ORM models in UniPilot."""
        pass

except ImportError:
    # Graceful fallback types when sqlalchemy is not yet installed in local environment
    class Base:  # type: ignore[no-redef]
        """Base declarative class placeholder."""
        pass

    AsyncSession = Any  # type: ignore[misc, assignment]
    async_sessionmaker = None  # type: ignore[assignment]
    create_async_engine = None  # type: ignore[assignment]

try:
    from backend.app.config.settings import settings
except ImportError:
    from app.config.settings import settings


# Create async database engine with connection pooling if sqlalchemy is installed
if create_async_engine is not None:
    engine = create_async_engine(
        settings.ASYNC_DATABASE_URL,
        echo=settings.DEBUG,
        future=True,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
    )

    AsyncSessionLocal = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
else:
    engine = None  # type: ignore[assignment]
    AsyncSessionLocal = None  # type: ignore[assignment]


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async database session per request."""
    if AsyncSessionLocal is None:
        raise RuntimeError(
            "SQLAlchemy is not installed. Please install requirements via 'pip install -r backend/requirements.txt'"
        )
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
