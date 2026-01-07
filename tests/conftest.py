"""Test configuration and fixtures for ADO Sync Analyzer V2."""

import asyncio
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.main import create_application
from app.domain.entities import Base
from app.infrastructure.persistence.database import get_db_session
from app.settings.config import settings


# Test database URL
TEST_DATABASE_URL = "sqlite+aiosqlite:///./test_ado_analyzer.db"


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session")
async def test_engine():
    """Create test database engine."""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        future=True
    )
    
    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    yield engine
    
    # Cleanup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    
    await engine.dispose()


@pytest_asyncio.fixture
async def test_session(test_engine):
    """Create test database session."""
    async_session = sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )
    
    async with async_session() as session:
        yield session


@pytest.fixture
def test_client(test_session):
    """Create test client with dependency overrides."""
    app = create_application()
    
    # Override database dependency
    async def override_get_db_session():
        yield test_session
    
    app.dependency_overrides[get_db_session] = override_get_db_session
    
    with TestClient(app) as client:
        yield client


@pytest.fixture
def sample_story_data():
    """Sample story data for testing."""
    return {
        "id": 1,
        "project_id": 1,
        "feature_id": 1,
        "ado_id": "123",
        "work_item_type": "User Story",
        "title": "Test User Story",
        "description": "This is a test user story for testing purposes",
        "acceptance_criteria": "Given a user, when they perform an action, then they should see a result",
        "state": "New",
        "changed_date": "2023-01-01T00:00:00Z",
        "rev": 1,
        "url": "https://dev.azure.com/test/123",
        "content_hash": "test_hash"
    }


@pytest.fixture
def sample_nfr_data():
    """Sample NFR data for testing."""
    return {
        "story_id": 1,
        "category": "Performance",
        "requirement": "The system should respond within 2 seconds",
        "priority": "High",
        "metric": "Response time < 2s",
        "model_version": "test_model",
        "confidence_score": 0.85
    }


@pytest.fixture
def sample_test_case_data():
    """Sample test case data for testing."""
    return {
        "story_id": 1,
        "title": "Test login with valid credentials",
        "description": "Verify user can login with correct username and password",
        "preconditions": "User account exists in the system",
        "steps": '["Navigate to login page", "Enter valid username", "Enter valid password", "Click login button"]',
        "expected_result": "User is successfully logged in and redirected to dashboard",
        "test_type": "Positive",
        "priority": "High",
        "model_version": "test_model"
    }


@pytest.fixture
def mock_llm_response():
    """Mock LLM response for testing."""
    return {
        "nfr_response": """
        {
            "requirements": [
                {
                    "category": "Performance",
                    "requirement": "The system should respond within 2 seconds",
                    "priority": "High",
                    "metric": "Response time < 2s"
                },
                {
                    "category": "Security",
                    "requirement": "All data should be encrypted in transit",
                    "priority": "High",
                    "metric": "100% HTTPS usage"
                }
            ]
        }
        """,
        "test_case_response": """
        {
            "test_cases": [
                {
                    "title": "Test login with valid credentials",
                    "description": "Verify successful login",
                    "preconditions": "User account exists",
                    "steps": [
                        "Navigate to login page",
                        "Enter valid credentials",
                        "Click login"
                    ],
                    "expected_result": "User is logged in",
                    "test_type": "Positive",
                    "priority": "High"
                }
            ]
        }
        """
    }


@pytest.fixture
def mock_analysis_engine():
    """Mock analysis engine for testing."""
    class MockAnalysisEngine:
        def __init__(self):
            self.model_name = "test_model"
        
        async def analyze_story_content(self, story_content: str, model_name: str = None):
            if "nfr" in story_content.lower():
                return """
                {
                    "requirements": [
                        {
                            "category": "Performance",
                            "requirement": "System should be fast",
                            "priority": "High",
                            "metric": "Response time < 2s"
                        }
                    ]
                }
                """
            elif "test" in story_content.lower():
                return """
                {
                    "test_cases": [
                        {
                            "title": "Test basic functionality",
                            "description": "Test the main feature",
                            "preconditions": "System is running",
                            "steps": ["Step 1", "Step 2"],
                            "expected_result": "Feature works",
                            "test_type": "Positive",
                            "priority": "High"
                        }
                    ]
                }
                """
            return "Mock response"
    
    return MockAnalysisEngine()


# Pytest configuration
def pytest_configure(config):
    """Configure pytest with custom markers."""
    config.addinivalue_line(
        "markers", "unit: mark test as a unit test"
    )
    config.addinivalue_line(
        "markers", "integration: mark test as an integration test"
    )
    config.addinivalue_line(
        "markers", "e2e: mark test as an end-to-end test"
    )
    config.addinivalue_line(
        "markers", "slow: mark test as slow running"
    )
    config.addinivalue_line(
        "markers", "llm: mark test as requiring LLM"
    )