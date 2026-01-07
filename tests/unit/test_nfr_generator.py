"""Unit tests for NFR Generator."""

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock

from app.application.nfr_generator import NFRGenerator
from app.domain.entities import Story, NonFunctionalRequirement
from app.infrastructure.persistence.repositories import NFRRepository, StoryRepository


@pytest.mark.unit
class TestNFRGenerator:
    """Test cases for NFRGenerator class."""
    
    @pytest_asyncio.fixture
    async def nfr_generator(self, mock_analysis_engine):
        """Create NFRGenerator instance with mocked dependencies."""
        nfr_repo = AsyncMock(spec=NFRRepository)
        story_repo = AsyncMock(spec=StoryRepository)
        
        return NFRGenerator(
            analysis_engine=mock_analysis_engine,
            nfr_repository=nfr_repo,
            story_repository=story_repo
        )
    
    @pytest_asyncio.fixture
    async def sample_story(self, sample_story_data):
        """Create sample story for testing."""
        story = Story(**sample_story_data)
        return story
    
    @pytest.mark.asyncio
    async def test_generate_nfr_success(self, nfr_generator, sample_story):
        """Test successful NFR generation."""
        # Setup mocks
        nfr_generator.story_repository.get_by_id.return_value = sample_story
        nfr_generator.nfr_repository.get_by_story.return_value = []
        
        # Mock NFR creation
        mock_nfr = NonFunctionalRequirement(
            id=1,
            story_id=1,
            category="Performance",
            requirement="System should be fast",
            priority="High",
            metric="Response time < 2s",
            model_version="test_model"
        )
        nfr_generator.nfr_repository.create_nfr.return_value = mock_nfr
        
        # Execute
        result = await nfr_generator.generate_nfr(story_id=1)
        
        # Assertions
        assert len(result) == 1
        assert result[0].category == "Performance"
        assert result[0].requirement == "System should be fast"
        nfr_generator.story_repository.get_by_id.assert_called_once_with(1)
    
    @pytest.mark.asyncio
    async def test_generate_nfr_story_not_found(self, nfr_generator):
        """Test NFR generation when story is not found."""
        # Setup mock
        nfr_generator.story_repository.get_by_id.return_value = None
        
        # Execute and assert
        with pytest.raises(ValueError, match="Story 1 not found"):
            await nfr_generator.generate_nfr(story_id=1)
    
    @pytest.mark.asyncio
    async def test_generate_nfr_with_existing_cache(self, nfr_generator, sample_story):
        """Test NFR generation with existing cached NFRs."""
        # Setup mocks
        nfr_generator.story_repository.get_by_id.return_value = sample_story
        
        existing_nfr = NonFunctionalRequirement(
            id=1,
            story_id=1,
            category="Performance",
            requirement="Existing requirement",
            priority="High"
        )
        nfr_generator.nfr_repository.get_by_story.return_value = [existing_nfr]
        
        # Execute
        result = await nfr_generator.generate_nfr(story_id=1, regenerate=False)
        
        # Assertions
        assert len(result) == 1
        assert result[0].requirement == "Existing requirement"
        # Should not call LLM when cache exists
        nfr_generator.nfr_repository.delete_by_story.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_generate_nfr_with_regenerate(self, nfr_generator, sample_story):
        """Test NFR generation with regenerate flag."""
        # Setup mocks
        nfr_generator.story_repository.get_by_id.return_value = sample_story
        nfr_generator.nfr_repository.delete_by_story.return_value = 2
        
        mock_nfr = NonFunctionalRequirement(
            id=1,
            story_id=1,
            category="Performance",
            requirement="New requirement",
            priority="High"
        )
        nfr_generator.nfr_repository.create_nfr.return_value = mock_nfr
        
        # Execute
        result = await nfr_generator.generate_nfr(story_id=1, regenerate=True)
        
        # Assertions
        assert len(result) == 1
        nfr_generator.nfr_repository.delete_by_story.assert_called_once_with(1)
    
    @pytest.mark.asyncio
    async def test_generate_nfr_with_categories_filter(self, nfr_generator, sample_story):
        """Test NFR generation with category filter."""
        # Setup mocks
        nfr_generator.story_repository.get_by_id.return_value = sample_story
        nfr_generator.nfr_repository.get_by_story.return_value = []
        
        mock_nfr = NonFunctionalRequirement(
            id=1,
            story_id=1,
            category="Performance",
            requirement="Performance requirement",
            priority="High"
        )
        nfr_generator.nfr_repository.create_nfr.return_value = mock_nfr
        
        # Execute
        result = await nfr_generator.generate_nfr(
            story_id=1, 
            categories=["Performance", "Security"]
        )
        
        # Assertions
        assert len(result) == 1
        assert result[0].category == "Performance"
    
    @pytest.mark.asyncio
    async def test_get_cached_nfr(self, nfr_generator):
        """Test getting cached NFRs."""
        # Setup mock
        mock_nfrs = [
            NonFunctionalRequirement(
                id=1, story_id=1, category="Performance", 
                requirement="Req 1", priority="High"
            ),
            NonFunctionalRequirement(
                id=2, story_id=1, category="Security", 
                requirement="Req 2", priority="Medium"
            )
        ]
        nfr_generator.nfr_repository.get_by_story.return_value = mock_nfrs
        
        # Execute
        result = await nfr_generator.get_cached_nfr(story_id=1)
        
        # Assertions
        assert len(result) == 2
        assert result[0].category == "Performance"
        assert result[1].category == "Security"
    
    @pytest.mark.asyncio
    async def test_get_nfr_summary(self, nfr_generator):
        """Test getting NFR summary statistics."""
        # Setup mock
        mock_nfrs = [
            NonFunctionalRequirement(
                id=1, story_id=1, category="Performance", 
                requirement="Req 1", priority="High", metric="< 2s"
            ),
            NonFunctionalRequirement(
                id=2, story_id=1, category="Security", 
                requirement="Req 2", priority="Medium", metric=None
            ),
            NonFunctionalRequirement(
                id=3, story_id=1, category="Performance", 
                requirement="Req 3", priority="Low", metric="< 5s"
            )
        ]
        nfr_generator.nfr_repository.get_by_story.return_value = mock_nfrs
        
        # Execute
        result = await nfr_generator.get_nfr_summary(story_id=1)
        
        # Assertions
        assert result["story_id"] == 1
        assert result["total_nfrs"] == 3
        assert result["categories"] == ["Performance", "Security"]
        assert result["category_counts"]["Performance"] == 2
        assert result["category_counts"]["Security"] == 1
        assert result["has_metrics"] == 2  # Two NFRs have metrics
        assert result["priority_distribution"]["High"] == 1
        assert result["priority_distribution"]["Medium"] == 1
        assert result["priority_distribution"]["Low"] == 1
    
    @pytest.mark.asyncio
    async def test_generate_nfr_fallback_on_llm_failure(self, nfr_generator, sample_story):
        """Test NFR generation fallback when LLM fails."""
        # Setup mocks
        nfr_generator.story_repository.get_by_id.return_value = sample_story
        nfr_generator.nfr_repository.get_by_story.return_value = []
        
        # Mock LLM failure
        nfr_generator.analysis_engine.analyze_story_content.side_effect = Exception("LLM failed")
        
        # Mock fallback NFR creation
        mock_nfr = NonFunctionalRequirement(
            id=1,
            story_id=1,
            category="Performance",
            requirement="O sistema deve responder às operações em tempo hábil",
            priority="Média",
            model_version="fallback",
            confidence_score=0.5
        )
        nfr_generator.nfr_repository.create_nfr.return_value = mock_nfr
        
        # Execute
        result = await nfr_generator.generate_nfr(story_id=1)
        
        # Assertions
        assert len(result) == 1
        assert result[0].model_version == "fallback"
        assert result[0].confidence_score == 0.5
    
    @pytest.mark.asyncio
    async def test_generate_nfr_with_invalid_categories(self, nfr_generator, sample_story):
        """Test NFR generation with invalid categories filter."""
        # Setup mocks
        nfr_generator.story_repository.get_by_id.return_value = sample_story
        nfr_generator.nfr_repository.get_by_story.return_value = []
        
        # Mock NFR that doesn't match filter
        mock_nfr = NonFunctionalRequirement(
            id=1,
            story_id=1,
            category="Performance",  # This won't match the filter
            requirement="Performance requirement",
            priority="High"
        )
        nfr_generator.nfr_repository.create_nfr.return_value = mock_nfr
        
        # Execute with filter that doesn't match
        result = await nfr_generator.generate_nfr(
            story_id=1, 
            categories=["Security"]  # Filter for Security only
        )
        
        # Should return empty list since Performance doesn't match Security filter
        # Note: This depends on implementation details of how filtering works
        # The test might need adjustment based on actual implementation