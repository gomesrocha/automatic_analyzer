"""Database engine and session management."""

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import StaticPool
from app.domain.entities import Base

from app.settings.config import settings

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages database engine and session lifecycle."""
    
    def __init__(self):
        self._engine = None
        self._initialized = False
    
    def _create_engine(self):
        """Create database engine with appropriate configuration."""
        database_url = settings.database_url
        
        # Convert sqlite:// to sqlite+aiosqlite:// for async support
        if database_url.startswith("sqlite://"):
            database_url = database_url.replace("sqlite://", "sqlite+aiosqlite://")
            
            # SQLite-specific configuration
            engine_kwargs = {
                "poolclass": StaticPool,
                "connect_args": {
                    "check_same_thread": False,
                    "timeout": 30,
                },
                "echo": settings.is_development,
            }
        else:
            # PostgreSQL or other database configuration
            engine_kwargs = {
                "pool_size": 10,
                "max_overflow": 20,
                "pool_pre_ping": True,
                "pool_recycle": 3600,
                "echo": settings.is_development,
            }
        
        return create_async_engine(database_url, **engine_kwargs)
    
    async def initialize(self):
        """Initialize database engine and create tables."""
        if self._initialized:
            return
        
        logger.info("Initializing database connection")
        self._engine = self._create_engine()
        
        # Create tables
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        
        self._initialized = True
        logger.info("Database initialized successfully")
    
    async def close(self):
        """Close database engine."""
        if self._engine:
            await self._engine.dispose()
            self._engine = None
            self._initialized = False
            logger.info("Database connection closed")
    
    @property
    def engine(self):
        """Get database engine."""
        if not self._initialized:
            raise RuntimeError("Database not initialized. Call initialize() first.")
        return self._engine
    
    @asynccontextmanager
    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Get database session with automatic cleanup."""
        if not self._initialized:
            await self.initialize()
        
        async with AsyncSession(self._engine) as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()


# Global database manager instance
db_manager = DatabaseManager()


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Dependency for getting database session in FastAPI."""
    async with db_manager.get_session() as session:
        yield session


async def init_database():
    """Initialize database - called during application startup."""
    await db_manager.initialize()


async def close_database():
    """Close database - called during application shutdown."""
    await db_manager.close()