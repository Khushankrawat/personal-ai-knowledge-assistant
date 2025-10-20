import asyncio
from contextlib import asynccontextmanager
from typing import AsyncGenerator
import asyncpg
from infrastructure.config import settings
from infrastructure.logging import get_logger

logger = get_logger(__name__)

# Global connection pool
_pool: asyncpg.Pool = None

async def init_db() -> None:
    """Initialize database connection pool"""
    global _pool
    try:
        _pool = await asyncpg.create_pool(
            settings.DATABASE_URL,
            min_size=5,
            max_size=20,
            command_timeout=60
        )
        logger.info("Database connection pool initialized")
    except Exception as e:
        logger.error("Failed to initialize database pool", error=str(e))
        raise

async def close_db() -> None:
    """Close database connection pool"""
    global _pool
    if _pool:
        await _pool.close()
        logger.info("Database connection pool closed")

@asynccontextmanager
async def get_connection() -> AsyncGenerator[asyncpg.Connection, None]:
    """Get a database connection from the pool"""
    if not _pool:
        raise RuntimeError("Database pool not initialized")
    
    async with _pool.acquire() as connection:
        yield connection

async def get_db() -> AsyncGenerator[asyncpg.Connection, None]:
    """Dependency to get database connection"""
    async with get_connection() as connection:
        yield connection

async def execute_query(query: str, *args) -> list:
    """Execute a query and return results"""
    async with get_connection() as conn:
        return await conn.fetch(query, *args)

async def execute_one(query: str, *args) -> dict:
    """Execute a query and return one result"""
    async with get_connection() as conn:
        return await conn.fetchrow(query, *args)

async def execute_command(query: str, *args) -> str:
    """Execute a command and return status"""
    async with get_connection() as conn:
        return await conn.execute(query, *args)
