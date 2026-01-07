"""Unit tests for Test Case Generator."""

import json
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock

from app.application.test_case_generator import TestCaseGenerator
from app.domain.entities import Story, TestCase
from app.infrastructure.persistence.repositories import TestCaseRepository, StoryRepository


@pytest.mark.unit
class TestTestCaseGenerator:
    """Test cases for TestCaseGenerator class."""
    
    @pytest_asyncio.fixture
    async def test_case_generator(self, mock_analysis_engine):
        """Create TestCaseGenerator instance with mocked dependencies."""
        test_case_repo = AsyncMock(spec=TestCaseRepository)
        story_repo = AsyncMock(spec=StoryRepository)
        
        return TestCaseGenerator(
            analysis_engine=mock_analysis_engine,
            test_case_repository=test_case_repo,
            story_repository=story_repo
        )
    
    @pytest_asyncio.fixture
    async def sample_story(self, sample_story_data):
        """Create sample story for testing."""
        return Story(**sample_story_data)
    
    @pytest.mark.asyncio
    async def test_generate_test_cases_success(self, test_case_generator, sample_story):
        """Test successful test case generation."""
        # Setup mocks
        test_case_generator.story_repository.get_by_id.return_value = sample_story
        test_case_generator.test_case_repository.get_by_story.return_value = []
        
        # Mock test case creation
        mock_test_case = TestCase(
            id=1,
            story_id=1,
            title="Test basic functionality",
            description="Test the main feature",
            preconditions="System is running",
            steps='["Step 1", "Step 2"]',
            expected_result="Feature works",
            test_type="Positive",
            priority="High",
            model_version="test_model"
        )
        test_case_generator.test_case_repository.create_test_case.return_value = mock_test_case
        
        # Execute
        result = await test_case_generator.generate_test_cases(story_id=1)
        
        # Assertions
        assert len(result) == 1
        assert result[0].title == "Test basic functionality"
        assert result[0].test_type == "Positive"
        test_case_generator.story_repository.get_by_id.assert_called_once_with(1)
    
    @pytest.mark.asyncio
    async def test_generate_test_cases_story_not_found(self, test_case_generator):
        """Test test case generation when story is not found."""
        # Setup mock
        test_case_generator.story_repository.get_by_id.return_value = None
        
        # Execute and assert
        with pytest.raises(ValueError, match="Story 1 not found"):
            await test_case_generator.generate_test_cases(story_id=1)
    
    @pytest.mark.asyncio
    async def test_generate_test_cases_with_existing_cache(self, test_case_generator, sample_story):
        """Test test case generation with existing cached test cases."""
        # Setup mocks
        test_case_generator.story_repository.get_by_id.return_value = sample_story
        
        existing_test_case = TestCase(
            id=1,
            story_id=1,
            title="Existing test case",
            steps='["Existing step"]',
            expected_result="Existing result",
            test_type="Positive"
        )
        test_case_generator.test_case_repository.get_by_story.return_value = [existing_test_case]
        
        # Execute
        result = await test_case_generator.generate_test_cases(story_id=1, regenerate=False)
        
        # Assertions
        assert len(result) == 1
        assert result[0].title == "Existing test case"
        # Should not call LLM when cache exists
        test_case_generator.test_case_repository.delete_by_story.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_generate_test_cases_with_regenerate(self, test_case_generator, sample_story):
        """Test test case generation with regenerate flag."""
        # Setup mocks
        test_case_generator.story_repository.get_by_id.return_value = sample_story
        test_case_generator.test_case_repository.delete_by_story.return_value = 3
        
        mock_test_case = TestCase(
            id=1,
            story_id=1,
            title="New test case",
            steps='["New step"]',
            expected_result="New result",
            test_type="Positive"
        )
        test_case_generator.test_case_repository.create_test_case.return_value = mock_test_case
        
        # Execute
        result = await test_case_generator.generate_test_cases(story_id=1, regenerate=True)
        
        # Assertions
        assert len(result) == 1
        test_case_generator.test_case_repository.delete_by_story.assert_called_once_with(1)
    
    @pytest.mark.asyncio
    async def test_generate_test_cases_with_type_filter(self, test_case_generator, sample_story):
        """Test test case generation with type filter."""
        # Setup mocks
        test_case_generator.story_repository.get_by_id.return_value = sample_story
        test_case_generator.test_case_repository.get_by_story.return_value = []
        
        mock_test_case = TestCase(
            id=1,
            story_id=1,
            title="Positive test case",
            steps='["Positive step"]',
            expected_result="Positive result",
            test_type="Positive"
        )
        test_case_generator.test_case_repository.create_test_case.return_value = mock_test_case
        
        # Execute
        result = await test_case_generator.generate_test_cases(
            story_id=1, 
            test_types=["Positive", "Negative"]
        )
        
        # Assertions
        assert len(result) == 1
        assert result[0].test_type == "Positive"
    
    @pytest.mark.asyncio
    async def test_get_cached_test_cases(self, test_case_generator):
        """Test getting cached test cases."""
        # Setup mock
        mock_test_cases = [
            TestCase(
                id=1, story_id=1, title="Test 1", 
                steps='["Step 1"]', expected_result="Result 1", test_type="Positive"
            ),
            TestCase(
                id=2, story_id=1, title="Test 2", 
                steps='["Step 2"]', expected_result="Result 2", test_type="Negative"
            )
        ]
        test_case_generator.test_case_repository.get_by_story.return_value = mock_test_cases
        
        # Execute
        result = await test_case_generator.get_cached_test_cases(story_id=1)
        
        # Assertions
        assert len(result) == 2
        assert result[0].test_type == "Positive"
        assert result[1].test_type == "Negative"
    
    @pytest.mark.asyncio
    async def test_get_test_case_summary(self, test_case_generator):
        """Test getting test case summary statistics."""
        # Setup mock
        mock_test_cases = [
            TestCase(
                id=1, story_id=1, title="Test 1", 
                steps='["Step 1", "Step 2"]', expected_result="Result 1", 
                test_type="Positive", priority="High"
            ),
            TestCase(
                id=2, story_id=1, title="Test 2", 
                steps='["Step 1"]', expected_result="Result 2", 
                test_type="Negative", priority="Medium"
            ),
            TestCase(
                id=3, story_id=1, title="Test 3", 
                steps='["Step 1", "Step 2", "Step 3"]', expected_result="Result 3", 
                test_type="Positive", priority="Low"
            )
        ]
        test_case_generator.test_case_repository.get_by_story.return_value = mock_test_cases
        
        # Execute
        result = await test_case_generator.get_test_case_summary(story_id=1)
        
        # Assertions
        assert result["story_id"] == 1
        assert result["total_test_cases"] == 3
        assert result["test_types"] == ["Positive", "Negative"]
        assert result["type_counts"]["Positive"] == 2
        assert result["type_counts"]["Negative"] == 1
        assert result["priority_distribution"]["High"] == 1
        assert result["priority_distribution"]["Medium"] == 1
        assert result["priority_distribution"]["Low"] == 1
        assert result["avg_steps_per_case"] == 2.0  # (2+1+3)/3 = 2.0
    
    @pytest.mark.asyncio
    async def test_parse_test_case_steps_valid_json(self, test_case_generator):
        """Test parsing valid JSON steps."""
        test_case = TestCase(
            id=1, story_id=1, title="Test", 
            steps='["Step 1", "Step 2", "Step 3"]',
            expected_result="Result", test_type="Positive"
        )
        
        result = test_case_generator.parse_test_case_steps(test_case)
        
        assert result == ["Step 1", "Step 2", "Step 3"]
    
    @pytest.mark.asyncio
    async def test_parse_test_case_steps_invalid_json(self, test_case_generator):
        """Test parsing invalid JSON steps (fallback)."""
        test_case = TestCase(
            id=1, story_id=1, title="Test", 
            steps='Invalid JSON string',
            expected_result="Result", test_type="Positive"
        )
        
        result = test_case_generator.parse_test_case_steps(test_case)
        
        assert result == ["Invalid JSON string"]
    
    @pytest.mark.asyncio
    async def test_generate_test_cases_fallback_on_llm_failure(self, test_case_generator, sample_story):
        """Test test case generation fallback when LLM fails."""
        # Setup mocks
        test_case_generator.story_repository.get_by_id.return_value = sample_story
        test_case_generator.test_case_repository.get_by_story.return_value = []
        
        # Mock LLM failure
        test_case_generator.analysis_engine.analyze_story_content.side_effect = Exception("LLM failed")
        
        # Mock fallback test case creation
        mock_test_case = TestCase(
            id=1,
            story_id=1,
            title="Teste básico - Test User Story",
            description="Teste do fluxo principal da funcionalidade",
            preconditions="Sistema disponível e usuário autenticado",
            steps='["Acessar a funcionalidade", "Executar a ação principal", "Verificar o resultado"]',
            expected_result="Funcionalidade executa conforme esperado",
            test_type="Positivo",
            priority="Alta",
            model_version="fallback"
        )
        test_case_generator.test_case_repository.create_test_case.return_value = mock_test_case
        
        # Execute
        result = await test_case_generator.generate_test_cases(story_id=1)
        
        # Assertions
        assert len(result) == 1
        assert result[0].model_version == "fallback"
        assert "básico" in result[0].title
    
    @pytest.mark.asyncio
    async def test_generate_test_cases_with_complex_steps(self, test_case_generator, sample_story):
        """Test test case generation with complex step structures."""
        # Setup mocks
        test_case_generator.story_repository.get_by_id.return_value = sample_story
        test_case_generator.test_case_repository.get_by_story.return_value = []
        
        # Mock test case with complex steps
        complex_steps = [
            "Navigate to the login page",
            "Enter username: 'testuser@example.com'",
            "Enter password: 'SecurePassword123!'",
            "Click the 'Sign In' button",
            "Wait for page to load",
            "Verify dashboard is displayed"
        ]
        
        mock_test_case = TestCase(
            id=1,
            story_id=1,
            title="Complex login test",
            steps=json.dumps(complex_steps),
            expected_result="User successfully logs in",
            test_type="Positive"
        )
        test_case_generator.test_case_repository.create_test_case.return_value = mock_test_case
        
        # Execute
        result = await test_case_generator.generate_test_cases(story_id=1)
        
        # Test parsing
        parsed_steps = test_case_generator.parse_test_case_steps(result[0])
        
        # Assertions
        assert len(parsed_steps) == 6
        assert "Navigate to the login page" in parsed_steps
        assert "testuser@example.com" in parsed_steps[1]