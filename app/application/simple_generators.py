"""Simplified generators that work without async issues."""

import json
import logging
from datetime import datetime
from typing import List, Optional, Dict, Any

from app.domain.entities import Story, NonFunctionalRequirement, TestCase

logger = logging.getLogger(__name__)


class SimpleNFRGenerator:
    """Simplified NFR generator with fallback templates."""
    
    NFR_TEMPLATES = {
        "Performance": [
            {
                "requirement": "The system should respond to user requests within 2 seconds under normal load",
                "priority": "High",
                "metric": "Response time < 2s"
            },
            {
                "requirement": "The system should handle at least 100 concurrent users without performance degradation",
                "priority": "Medium",
                "metric": "100+ concurrent users"
            }
        ],
        "Security": [
            {
                "requirement": "All user inputs must be validated and sanitized to prevent injection attacks",
                "priority": "High",
                "metric": "Input validation coverage 100%"
            },
            {
                "requirement": "User authentication must use secure protocols (HTTPS, JWT)",
                "priority": "High",
                "metric": "HTTPS + JWT implementation"
            }
        ],
        "Usability": [
            {
                "requirement": "The user interface should be intuitive and require minimal training",
                "priority": "Medium",
                "metric": "User satisfaction > 80%"
            },
            {
                "requirement": "The system should provide clear error messages and feedback",
                "priority": "Medium",
                "metric": "Error message clarity score > 4/5"
            }
        ],
        "Reliability": [
            {
                "requirement": "The system should have 99.9% uptime availability",
                "priority": "High",
                "metric": "Uptime >= 99.9%"
            },
            {
                "requirement": "The system should gracefully handle and recover from failures",
                "priority": "High",
                "metric": "Mean Time To Recovery < 5 minutes"
            }
        ],
        "Scalability": [
            {
                "requirement": "The system should scale horizontally to handle increased load",
                "priority": "Medium",
                "metric": "Auto-scaling capability"
            },
            {
                "requirement": "Database performance should remain stable with data growth",
                "priority": "Medium",
                "metric": "Query performance < 100ms with 10x data"
            }
        ],
        "Maintainability": [
            {
                "requirement": "Code should follow established coding standards and be well-documented",
                "priority": "Medium",
                "metric": "Code coverage > 80%"
            },
            {
                "requirement": "The system should support easy deployment and configuration updates",
                "priority": "Medium",
                "metric": "Deployment time < 10 minutes"
            }
        ]
    }
    
    @classmethod
    def generate_nfrs_for_story(
        cls, 
        story: Story, 
        categories: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """Generate NFRs for a story using templates."""
        if not categories:
            categories = ["Performance", "Security", "Usability"]
        
        nfrs = []
        
        for category in categories:
            if category in cls.NFR_TEMPLATES:
                templates = cls.NFR_TEMPLATES[category]
                
                # Customize based on story content
                for template in templates:
                    nfr = {
                        "category": category,
                        "requirement": cls._customize_requirement(template["requirement"], story),
                        "priority": template["priority"],
                        "metric": template.get("metric"),
                        "model_version": "template-based-v1.0"
                    }
                    nfrs.append(nfr)
        
        return nfrs
    
    @classmethod
    def _customize_requirement(cls, template: str, story: Story) -> str:
        """Customize requirement template based on story content."""
        # Simple customization based on story title/description
        if story.title and "login" in story.title.lower():
            template = template.replace("system", "authentication system")
        elif story.title and "payment" in story.title.lower():
            template = template.replace("system", "payment system")
        elif story.title and "report" in story.title.lower():
            template = template.replace("system", "reporting system")
        
        return template


class SimpleTestCaseGenerator:
    """Simplified test case generator with templates."""
    
    TEST_TEMPLATES = {
        "Positive": [
            {
                "title": "Valid input test",
                "description": "Test the functionality with valid inputs",
                "preconditions": "System is available and user has required permissions",
                "steps": [
                    "Navigate to the feature",
                    "Enter valid input data",
                    "Submit the form/request",
                    "Verify successful completion"
                ],
                "expected_result": "Feature works as expected with valid inputs",
                "priority": "High"
            }
        ],
        "Negative": [
            {
                "title": "Invalid input test",
                "description": "Test the functionality with invalid inputs",
                "preconditions": "System is available",
                "steps": [
                    "Navigate to the feature",
                    "Enter invalid input data",
                    "Submit the form/request",
                    "Verify error handling"
                ],
                "expected_result": "System displays appropriate error message",
                "priority": "High"
            }
        ],
        "Edge": [
            {
                "title": "Boundary value test",
                "description": "Test the functionality with boundary values",
                "preconditions": "System is available",
                "steps": [
                    "Navigate to the feature",
                    "Enter boundary value data",
                    "Submit the form/request",
                    "Verify behavior at boundaries"
                ],
                "expected_result": "System handles boundary values correctly",
                "priority": "Medium"
            }
        ]
    }
    
    @classmethod
    def generate_test_cases_for_story(
        cls, 
        story: Story, 
        test_types: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """Generate test cases for a story using templates."""
        if not test_types:
            test_types = ["Positive", "Negative"]
        
        test_cases = []
        
        for test_type in test_types:
            if test_type in cls.TEST_TEMPLATES:
                templates = cls.TEST_TEMPLATES[test_type]
                
                for template in templates:
                    test_case = {
                        "title": cls._customize_title(template["title"], story),
                        "description": cls._customize_description(template["description"], story),
                        "preconditions": template["preconditions"],
                        "steps": template["steps"],
                        "expected_result": cls._customize_expected_result(template["expected_result"], story),
                        "test_type": test_type,
                        "priority": template["priority"],
                        "model_version": "template-based-v1.0"
                    }
                    test_cases.append(test_case)
        
        return test_cases
    
    @classmethod
    def _customize_title(cls, template: str, story: Story) -> str:
        """Customize test case title based on story."""
        if story.title:
            feature_name = story.title.split(" - ")[0] if " - " in story.title else story.title
            return f"{template} - {feature_name}"
        return template
    
    @classmethod
    def _customize_description(cls, template: str, story: Story) -> str:
        """Customize test case description based on story."""
        if story.title:
            return template.replace("functionality", f"'{story.title}' functionality")
        return template
    
    @classmethod
    def _customize_expected_result(cls, template: str, story: Story) -> str:
        """Customize expected result based on story."""
        if story.title and "cadastro" in story.title.lower():
            return template.replace("Feature works", "Registration feature works")
        elif story.title and "login" in story.title.lower():
            return template.replace("Feature works", "Login feature works")
        return template


class SimpleAnalyzer:
    """Simplified story analyzer."""
    
    @classmethod
    def analyze_story_quality(cls, story: Story) -> Dict[str, Any]:
        """Analyze story quality using simple heuristics."""
        scores = {
            "clarity_score": cls._calculate_clarity_score(story),
            "completeness_score": cls._calculate_completeness_score(story),
            "testability_score": cls._calculate_testability_score(story)
        }
        
        overall_score = sum(scores.values()) / len(scores)
        
        return {
            "analysis_overall": round(overall_score, 1),
            "clarity_score": scores["clarity_score"],
            "completeness_score": scores["completeness_score"],
            "testability_score": scores["testability_score"],
            "suggestions": cls._generate_suggestions(story, scores),
            "issues_found": cls._identify_issues(story, scores),
            "model_version": "heuristic-analyzer-v1.0",
            "processing_time_ms": 50  # Simulated processing time
        }
    
    @classmethod
    def _calculate_clarity_score(cls, story: Story) -> float:
        """Calculate clarity score based on title and description."""
        score = 0
        
        if story.title and len(story.title) > 10:
            score += 30
        if story.description and len(story.description) > 50:
            score += 40
        if story.acceptance_criteria and len(story.acceptance_criteria) > 20:
            score += 30
        
        return min(score, 100)
    
    @classmethod
    def _calculate_completeness_score(cls, story: Story) -> float:
        """Calculate completeness score."""
        score = 0
        
        if story.title:
            score += 25
        if story.description:
            score += 35
        if story.acceptance_criteria:
            score += 40
        
        return min(score, 100)
    
    @classmethod
    def _calculate_testability_score(cls, story: Story) -> float:
        """Calculate testability score."""
        score = 50  # Base score
        
        if story.acceptance_criteria:
            score += 30
        if story.description and any(word in story.description.lower() 
                                   for word in ["should", "must", "will", "can"]):
            score += 20
        
        return min(score, 100)
    
    @classmethod
    def _generate_suggestions(cls, story: Story, scores: Dict[str, float]) -> str:
        """Generate improvement suggestions."""
        suggestions = []
        
        if scores["clarity_score"] < 70:
            suggestions.append("Consider adding more detailed description")
        if scores["completeness_score"] < 70:
            suggestions.append("Add clear acceptance criteria")
        if scores["testability_score"] < 70:
            suggestions.append("Include specific, measurable requirements")
        
        if not suggestions:
            suggestions.append("Story looks good! Consider adding more specific metrics.")
        
        return "; ".join(suggestions)
    
    @classmethod
    def _identify_issues(cls, story: Story, scores: Dict[str, float]) -> str:
        """Identify potential issues."""
        issues = []
        
        if not story.acceptance_criteria:
            issues.append("Missing acceptance criteria")
        if not story.description or len(story.description) < 20:
            issues.append("Description too brief")
        if scores["clarity_score"] < 50:
            issues.append("Low clarity score")
        
        if not issues:
            return "No significant issues found"
        
        return "; ".join(issues)