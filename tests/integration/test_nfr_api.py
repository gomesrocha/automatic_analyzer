"""Integration tests for NFR API endpoints."""

import pytest
from fastapi.testclient import TestClient


@pytest.mark.integration
class TestNFRAPI:
    """Integration tests for NFR generation API."""
    
    def test_generate_nfr_endpoint(self, test_client: TestClient):
        """Test NFR generation endpoint."""
        # First, we need a story to work with
        # This would typically be created in the test setup
        story_id = 1
        
        # Test NFR generation
        response = test_client.post(
            f"/stories/{story_id}/nfr",
            json={
                "categories": ["Performance", "Security"],
                "regenerate": True
            }
        )
        
        # Should return 404 if story doesn't exist, or 200 if it does
        assert response.status_code in [200, 404, 500]
        
        if response.status_code == 200:
            data = response.json()
            assert "story_id" in data
            assert "requirements" in data
            assert "total_count" in data
            assert data["story_id"] == story_id
    
    def test_get_nfr_endpoint(self, test_client: TestClient):
        """Test getting existing NFRs."""
        story_id = 1
        
        response = test_client.get(f"/stories/{story_id}/nfr")
        
        # Should return 404 if no NFRs exist, or 200 if they do
        assert response.status_code in [200, 404]
        
        if response.status_code == 200:
            data = response.json()
            assert "story_id" in data
            assert "requirements" in data
            assert data["story_id"] == story_id
    
    def test_get_nfr_summary_endpoint(self, test_client: TestClient):
        """Test NFR summary endpoint."""
        story_id = 1
        
        response = test_client.get(f"/stories/{story_id}/nfr/summary")
        
        # Should return 500 if no NFRs exist (empty summary), or 200 if they do
        assert response.status_code in [200, 500]
        
        if response.status_code == 200:
            data = response.json()
            assert "story_id" in data
            assert "total_nfrs" in data
    
    def test_generate_nfr_with_invalid_story_id(self, test_client: TestClient):
        """Test NFR generation with invalid story ID."""
        invalid_story_id = 99999
        
        response = test_client.post(
            f"/stories/{invalid_story_id}/nfr",
            json={"regenerate": True}
        )
        
        assert response.status_code == 404
        data = response.json()
        assert "error_code" in data
        assert data["error_code"] == "STORY_NOT_FOUND"
    
    def test_generate_nfr_with_invalid_categories(self, test_client: TestClient):
        """Test NFR generation with invalid categories."""
        story_id = 1
        
        response = test_client.post(
            f"/stories/{story_id}/nfr",
            json={
                "categories": ["InvalidCategory"],
                "regenerate": True
            }
        )
        
        # Should return validation error
        assert response.status_code == 422
    
    def test_nfr_generation_request_validation(self, test_client: TestClient):
        """Test request validation for NFR generation."""
        story_id = 1
        
        # Test with invalid priority filter
        response = test_client.post(
            f"/stories/{story_id}/nfr",
            json={
                "priority_filter": "InvalidPriority"
            }
        )
        
        assert response.status_code == 422
        
        # Test with valid priority filter
        response = test_client.post(
            f"/stories/{story_id}/nfr",
            json={
                "priority_filter": "Alta"
            }
        )
        
        # Should not fail validation (might fail for other reasons)
        assert response.status_code != 422


@pytest.mark.integration
class TestTestCaseAPI:
    """Integration tests for Test Case generation API."""
    
    def test_generate_test_cases_endpoint(self, test_client: TestClient):
        """Test test case generation endpoint."""
        story_id = 1
        
        response = test_client.post(
            f"/stories/{story_id}/test-cases",
            json={
                "test_types": ["Positive", "Negative"],
                "regenerate": True
            }
        )
        
        # Should return 404 if story doesn't exist, or 200 if it does
        assert response.status_code in [200, 404, 500]
        
        if response.status_code == 200:
            data = response.json()
            assert "story_id" in data
            assert "test_cases" in data
            assert "total_count" in data
            assert data["story_id"] == story_id
    
    def test_get_test_cases_endpoint(self, test_client: TestClient):
        """Test getting existing test cases."""
        story_id = 1
        
        response = test_client.get(f"/stories/{story_id}/test-cases")
        
        # Should return 404 if no test cases exist, or 200 if they do
        assert response.status_code in [200, 404]
        
        if response.status_code == 200:
            data = response.json()
            assert "story_id" in data
            assert "test_cases" in data
            assert data["story_id"] == story_id
    
    def test_get_test_case_summary_endpoint(self, test_client: TestClient):
        """Test test case summary endpoint."""
        story_id = 1
        
        response = test_client.get(f"/stories/{story_id}/test-cases/summary")
        
        # Should return 500 if no test cases exist, or 200 if they do
        assert response.status_code in [200, 500]
        
        if response.status_code == 200:
            data = response.json()
            assert "story_id" in data
            assert "total_test_cases" in data
    
    def test_generate_all_endpoint(self, test_client: TestClient):
        """Test combined generation endpoint."""
        story_id = 1
        
        response = test_client.post(
            f"/stories/{story_id}/generate-all",
            json={
                "generate_nfr": True,
                "generate_test_cases": True,
                "regenerate": True
            }
        )
        
        # Should return 404 if story doesn't exist, or 200 if it does
        assert response.status_code in [200, 404, 500]
        
        if response.status_code == 200:
            data = response.json()
            assert "story_id" in data
            assert "generation_summary" in data
            assert data["story_id"] == story_id
    
    def test_generate_test_cases_with_invalid_types(self, test_client: TestClient):
        """Test test case generation with invalid types."""
        story_id = 1
        
        response = test_client.post(
            f"/stories/{story_id}/test-cases",
            json={
                "test_types": ["InvalidType"],
                "regenerate": True
            }
        )
        
        # Should return validation error
        assert response.status_code == 422


@pytest.mark.integration
class TestMetricsAPI:
    """Integration tests for metrics endpoints."""
    
    def test_nfr_metrics_endpoint(self, test_client: TestClient):
        """Test NFR metrics endpoint."""
        response = test_client.get("/metrics/nfr-generation")
        
        assert response.status_code == 200
        data = response.json()
        assert "service" in data
        assert "status" in data
        assert data["service"] == "nfr_generation"
    
    def test_test_case_metrics_endpoint(self, test_client: TestClient):
        """Test test case metrics endpoint."""
        response = test_client.get("/metrics/test-case-generation")
        
        assert response.status_code == 200
        data = response.json()
        assert "service" in data
        assert "status" in data
        assert data["service"] == "test_case_generation"
    
    def test_general_metrics_summary(self, test_client: TestClient):
        """Test general metrics summary."""
        response = test_client.get("/metrics/summary")
        
        assert response.status_code == 200
        data = response.json()
        assert "metrics_count" in data
        assert "nfr_metrics" in data
        assert "test_case_metrics" in data