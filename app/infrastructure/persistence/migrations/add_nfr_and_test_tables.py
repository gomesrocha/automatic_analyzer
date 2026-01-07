"""
Migration: Add Non-Functional Requirements and Test Cases tables

This migration adds support for:
1. Non-functional requirements generation from user stories
2. Test case generation from user stories
"""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def upgrade(session: AsyncSession) -> None:
    """Apply the migration."""
    
    # Create non_functional_requirements table
    await session.execute(text("""
        CREATE TABLE IF NOT EXISTS non_functional_requirements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            story_id INTEGER NOT NULL,
            category VARCHAR(100) NOT NULL,
            requirement TEXT NOT NULL,
            priority VARCHAR(20),
            metric VARCHAR(255),
            generated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            model_version VARCHAR(100),
            confidence_score REAL,
            FOREIGN KEY (story_id) REFERENCES stories (id) ON DELETE CASCADE
        )
    """))
    
    # Create test_cases table
    await session.execute(text("""
        CREATE TABLE IF NOT EXISTS test_cases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            story_id INTEGER NOT NULL,
            title VARCHAR(255) NOT NULL,
            description TEXT,
            preconditions TEXT,
            steps TEXT NOT NULL,
            expected_result TEXT NOT NULL,
            test_type VARCHAR(50) NOT NULL,
            priority VARCHAR(20),
            generated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            model_version VARCHAR(100),
            FOREIGN KEY (story_id) REFERENCES stories (id) ON DELETE CASCADE
        )
    """))
    
    # Create indexes for better performance
    await session.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_nfr_story_id ON non_functional_requirements (story_id)
    """))
    
    await session.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_nfr_category ON non_functional_requirements (category)
    """))
    
    await session.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_test_cases_story_id ON test_cases (story_id)
    """))
    
    await session.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_test_cases_type ON test_cases (test_type)
    """))
    
    await session.commit()


async def downgrade(session: AsyncSession) -> None:
    """Rollback the migration."""
    
    # Drop indexes
    await session.execute(text("DROP INDEX IF EXISTS idx_test_cases_type"))
    await session.execute(text("DROP INDEX IF EXISTS idx_test_cases_story_id"))
    await session.execute(text("DROP INDEX IF EXISTS idx_nfr_category"))
    await session.execute(text("DROP INDEX IF EXISTS idx_nfr_story_id"))
    
    # Drop tables
    await session.execute(text("DROP TABLE IF EXISTS test_cases"))
    await session.execute(text("DROP TABLE IF EXISTS non_functional_requirements"))
    
    await session.commit()


# Migration metadata
MIGRATION_ID = "add_nfr_and_test_tables"
MIGRATION_DESCRIPTION = "Add Non-Functional Requirements and Test Cases tables"
DEPENDS_ON = []  # No dependencies, can run independently