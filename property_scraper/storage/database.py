"""Database connection and session management."""

from contextlib import asynccontextmanager
from typing import AsyncIterator, Optional

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from property_scraper.config import get_settings
from property_scraper.models.database import Base
from property_scraper.utils.logging import get_logger

logger = get_logger(__name__)


class DatabaseManager:
    """Manages database connections and sessions."""

    def __init__(
        self,
        database_url: Optional[str] = None,
        echo: bool = False,
    ):
        """Initialize database manager.

        Args:
            database_url: Database URL (default: from settings)
            echo: Whether to echo SQL statements
        """
        self.settings = get_settings()
        self.database_url = database_url or self.settings.database.database_url
        self.echo = echo

        # Determine if SQLite
        self._is_sqlite = "sqlite" in self.database_url

        # Create engine with appropriate settings
        engine_kwargs = {
            "echo": self.echo,
        }

        if self._is_sqlite:
            # SQLite-specific settings
            engine_kwargs["connect_args"] = {"check_same_thread": False}
            engine_kwargs["poolclass"] = StaticPool
        else:
            # PostgreSQL settings
            engine_kwargs["pool_size"] = self.settings.database.pool_size
            engine_kwargs["max_overflow"] = self.settings.database.pool_max_overflow

        self._engine: AsyncEngine = create_async_engine(
            self.database_url,
            **engine_kwargs,
        )

        self._session_factory = async_sessionmaker(
            self._engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

        logger.info(f"Database manager initialized: {self._mask_url(self.database_url)}")

    def _mask_url(self, url: str) -> str:
        """Mask sensitive parts of database URL for logging."""
        if "@" in url:
            # Mask password
            import re
            return re.sub(r"://[^:]+:[^@]+@", "://***:***@", url)
        return url

    @property
    def engine(self) -> AsyncEngine:
        """Get the async engine."""
        return self._engine

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        """Get an async session context.

        Yields:
            AsyncSession instance
        """
        session = self._session_factory()
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

    async def create_tables(self) -> None:
        """Create all database tables."""
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables created")

    async def drop_tables(self) -> None:
        """Drop all database tables."""
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        logger.warning("Database tables dropped")

    async def close(self) -> None:
        """Close database connections."""
        await self._engine.dispose()
        logger.info("Database connections closed")

    async def health_check(self) -> bool:
        """Check database connectivity.

        Returns:
            True if database is accessible
        """
        try:
            async with self.session() as session:
                await session.execute("SELECT 1")
            return True
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return False


# Global database manager instance
_db_manager: Optional[DatabaseManager] = None


def get_db_manager() -> DatabaseManager:
    """Get the global database manager instance.

    Returns:
        DatabaseManager instance
    """
    global _db_manager

    if _db_manager is None:
        _db_manager = DatabaseManager()

    return _db_manager


async def init_database(
    database_url: Optional[str] = None,
    create_tables: bool = True,
) -> DatabaseManager:
    """Initialize the database.

    Args:
        database_url: Optional database URL override
        create_tables: Whether to create tables

    Returns:
        DatabaseManager instance
    """
    global _db_manager

    # Ensure data directory exists
    settings = get_settings()
    settings.ensure_directories()

    # Create manager
    _db_manager = DatabaseManager(database_url=database_url)

    if create_tables:
        await _db_manager.create_tables()

    return _db_manager


async def close_database() -> None:
    """Close database connections."""
    global _db_manager

    if _db_manager:
        await _db_manager.close()
        _db_manager = None
