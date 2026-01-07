"""INVEST criteria validator for User Stories."""

import logging
import re
from typing import Optional, Dict, Any
from dataclasses import dataclass

from app.domain.entities import Story, Analysis
from app.infrastructure.analysis.local_llm_engine import LocalLLMEngine

logger = logging.getLogger(__name__)


@dataclass
class INVESTScores:
    """INVEST scores for a User Story."""
    independent: int
    negotiable: int
    valuable: int
    estimable: int
    small: int
    testable: int
    
    def to_dict(self) -> Dict[str, int]:
        """Convert to dictionary."""
        return {
            'independent': self.independent,
            'negotiable': self.negotiable,
            'valuable': self.valuable,
            'estimable': self.estimable,
            'small': self.small,
            'testable': self.testable
        }
    
    def average(self) -> float:
        """Calculate average score."""
        scores = [
            self.independent, self.negotiable, self.valuable,
            self.estimable, self.small, self.testable
        ]
        return sum(scores) / len(scores)


@dataclass
class INVESTAnalysis:
    """Complete INVEST analysis result."""
    story_id: int
    independent_score: int
    negotiable_score: int
    valuable_score: int
    estimable_score: int
    small_score: int
    testable_score: int
    overall_score: int
    has_acceptance_criteria: bool
    penalty_reason: Optional[str] = None
    recommendations: Optional[str] = None
    raw_analysis: Optional[str] = None
    
    @property
    def invest_scores(self) -> INVESTScores:
        """Get INVEST scores as INVESTScores object."""
        return INVESTScores(
            independent=self.independent_score,
            negotiable=self.negotiable_score,
            valuable=self.valuable_score,
            estimable=self.estimable_score,
            small=self.small_score,
            testable=self.testable_score
        )


class INVESTValidator:
    """Validates User Stories against INVEST criteria."""
    
    def __init__(self, llm_engine: LocalLLMEngine):
        self.llm_engine = llm_engine
        from app.application.invest_scoring_engine import INVESTScoringEngine
        self.scoring_engine = INVESTScoringEngine()
    
    async def validate_story(self, story: Story) -> INVESTAnalysis:
        """Validate story against INVEST criteria."""
        logger.info(
            f"Starting INVEST validation for story {story.id}",
            extra={
                "story_id": story.id,
                "story_title": story.title[:50],
                "has_acceptance_criteria": bool(story.acceptance_criteria)
            }
        )
        
        # Check for acceptance criteria first
        has_criteria = self._has_acceptance_criteria(story)
        
        if not has_criteria:
            logger.warning(
                f"Story {story.id} lacks acceptance criteria, applying penalty",
                extra={
                    "story_id": story.id,
                    "penalty_reason": "missing_acceptance_criteria"
                }
            )
            return self._create_penalty_analysis(story, "missing_acceptance_criteria")
        
        try:
            # Generate INVEST analysis using LLM
            invest_prompt = self._generate_invest_prompt(story)
            llm_response = await self.llm_engine.generate_analysis(invest_prompt)
            
            # Parse INVEST scores
            invest_scores = self._parse_invest_scores(llm_response.text)
            
            # Calculate final score
            final_score = self.scoring_engine.calculate_score(invest_scores, story)
            
            # Extract recommendations
            recommendations = self._extract_recommendations(llm_response.text)
            
            result = INVESTAnalysis(
                story_id=story.id,
                independent_score=invest_scores.independent,
                negotiable_score=invest_scores.negotiable,
                valuable_score=invest_scores.valuable,
                estimable_score=invest_scores.estimable,
                small_score=invest_scores.small,
                testable_score=invest_scores.testable,
                overall_score=final_score,
                has_acceptance_criteria=True,
                penalty_reason=None,
                recommendations=recommendations,
                raw_analysis=llm_response.text
            )
            
            logger.info(
                f"INVEST validation completed for story {story.id}",
                extra={
                    "story_id": story.id,
                    "overall_score": final_score,
                    "invest_average": invest_scores.average(),
                    "testable_score": invest_scores.testable
                }
            )
            
            return result
            
        except Exception as e:
            logger.error(
                f"INVEST validation failed for story {story.id}: {e}",
                extra={
                    "story_id": story.id,
                    "error": str(e)
                }
            )
            # Return penalty analysis on error
            return self._create_penalty_analysis(story, f"analysis_error: {str(e)}")
    
    def _has_acceptance_criteria(self, story: Story) -> bool:
        """Check if story has meaningful acceptance criteria."""
        criteria = story.acceptance_criteria
        
        # Check if criteria exists and has minimum length
        if not criteria or len(criteria.strip()) < 10:
            return False
        
        # Check for meaningful content (not just placeholders)
        placeholder_patterns = [
            r'\btbd\b', r'\btodo\b', r'\bto be defined\b', r'\bpending\b', 
            r'\bn/a\b', r'\bnone\b', r'\bempty\b', r'\bplaceholder\b',
            r'^\s*-\s*$', r'^\s*\.\.\.\s*$', r'^\s*tbc\b'
        ]
        
        criteria_lower = criteria.lower().strip()
        
        # Check if criteria is just placeholder text
        for pattern in placeholder_patterns:
            if re.search(pattern, criteria_lower):
                return False
        
        # Check if criteria has some structure (bullet points, numbers, etc.)
        has_structure = any([
            re.search(r'^\s*[-*•]\s+', criteria, re.MULTILINE),  # Bullet points
            re.search(r'^\s*\d+\.\s+', criteria, re.MULTILINE),  # Numbered lists
            re.search(r'\bgiven\b.*\bwhen\b.*\bthen\b', criteria_lower),  # BDD format
            re.search(r'\bshould\b', criteria_lower),  # Should statements
            len(criteria.split('\n')) > 1  # Multiple lines
        ])
        
        return has_structure
    
    def _create_penalty_analysis(self, story: Story, reason: str) -> INVESTAnalysis:
        """Create analysis with penalty for missing criteria."""
        logger.debug(
            f"Creating penalty analysis for story {story.id}",
            extra={
                "story_id": story.id,
                "penalty_reason": reason
            }
        )
        
        # Assign low scores but not all 1s to allow some differentiation
        return INVESTAnalysis(
            story_id=story.id,
            independent_score=2,  # Might be somewhat independent
            negotiable_score=2,   # Might have some negotiability
            valuable_score=2,     # Might have some value
            estimable_score=1,    # Hard to estimate without criteria
            small_score=2,        # Size might be reasonable
            testable_score=1,     # Cannot test without criteria
            overall_score=2,      # Maximum score for stories without criteria
            has_acceptance_criteria=False,
            penalty_reason=reason,
            recommendations="Add clear, testable acceptance criteria to improve story quality and testability.",
            raw_analysis=f"Penalty analysis applied: {reason}"
        )
    
    def _generate_invest_prompt(self, story: Story) -> str:
        """Generate INVEST analysis prompt for LLM."""
        return f"""
Analyze the following User Story against the INVEST criteria and provide detailed scoring.

User Story:
Title: {story.title}
Description: {story.description or 'No description provided'}
Acceptance Criteria: {story.acceptance_criteria or 'No acceptance criteria provided'}

INVEST Criteria Analysis:
Rate each criterion from 1-5 (1=Poor, 2=Below Average, 3=Average, 4=Good, 5=Excellent)

INDEPENDENT (1-5): Can this story be developed independently of other stories?
- Consider dependencies on other features, teams, or external systems
- Score: [1-5]
- Explanation: [detailed reasoning]

NEGOTIABLE (1-5): Can the scope and implementation details be discussed and adjusted?
- Consider if requirements are too rigid or allow for flexibility
- Score: [1-5]
- Explanation: [detailed reasoning]

VALUABLE (1-5): Does this story provide clear business value to users or stakeholders?
- Consider user benefit, business impact, and stakeholder value
- Score: [1-5]
- Explanation: [detailed reasoning]

ESTIMABLE (1-5): Can the development effort be reasonably estimated?
- Consider clarity of requirements, technical complexity, and unknowns
- Score: [1-5]
- Explanation: [detailed reasoning]

SMALL (1-5): Is this story appropriately sized for a single iteration?
- Consider scope, complexity, and development time
- Score: [1-5]
- Explanation: [detailed reasoning]

TESTABLE (1-5): Can this story be tested with clear pass/fail criteria?
- CRITICAL: Stories without acceptance criteria automatically score 1
- Consider clarity of acceptance criteria and testability
- Score: [1-5]
- Explanation: [detailed reasoning]

OVERALL_ASSESSMENT:
- Overall INVEST Score: [calculated average]
- Critical Issues: [list any major problems]
- Recommendations: [specific improvements needed]

ACCEPTANCE_CRITERIA_ANALYSIS:
- Has Acceptance Criteria: [Yes/No]
- Criteria Quality: [Poor/Fair/Good/Excellent]
- Testability Impact: [how criteria affect testing]
"""
    
    def _parse_invest_scores(self, response_text: str) -> INVESTScores:
        """Parse INVEST scores from LLM response."""
        scores = {}
        
        # Patterns to extract scores
        patterns = {
            'independent': r'INDEPENDENT.*?Score:\s*(\d)',
            'negotiable': r'NEGOTIABLE.*?Score:\s*(\d)',
            'valuable': r'VALUABLE.*?Score:\s*(\d)',
            'estimable': r'ESTIMABLE.*?Score:\s*(\d)',
            'small': r'SMALL.*?Score:\s*(\d)',
            'testable': r'TESTABLE.*?Score:\s*(\d)'
        }
        
        for criterion, pattern in patterns.items():
            match = re.search(pattern, response_text, re.IGNORECASE | re.DOTALL)
            if match:
                score = int(match.group(1))
                # Validate score range
                scores[criterion] = max(1, min(5, score))
            else:
                # Default to poor score if not found
                scores[criterion] = 1
                logger.warning(
                    f"Could not extract {criterion} score from LLM response",
                    extra={"criterion": criterion, "response_preview": response_text[:200]}
                )
        
        return INVESTScores(
            independent=scores.get('independent', 1),
            negotiable=scores.get('negotiable', 1),
            valuable=scores.get('valuable', 1),
            estimable=scores.get('estimable', 1),
            small=scores.get('small', 1),
            testable=scores.get('testable', 1)
        )
    
    def _extract_recommendations(self, response_text: str) -> str:
        """Extract recommendations from LLM response."""
        # Look for recommendations section
        recommendations_match = re.search(
            r'Recommendations:\s*(.+?)(?:\n\n|\nACCEPTANCE_CRITERIA|$)',
            response_text,
            re.IGNORECASE | re.DOTALL
        )
        
        if recommendations_match:
            return recommendations_match.group(1).strip()
        
        # Fallback: look for any improvement suggestions
        improvement_patterns = [
            r'improvements?\s+needed:?\s*(.+?)(?:\n\n|$)',
            r'suggestions?:?\s*(.+?)(?:\n\n|$)',
            r'consider:?\s*(.+?)(?:\n\n|$)'
        ]
        
        for pattern in improvement_patterns:
            match = re.search(pattern, response_text, re.IGNORECASE | re.DOTALL)
            if match:
                return match.group(1).strip()
        
        return "No specific recommendations provided."
    
    def validate_existing_analysis(self, analysis: Analysis) -> bool:
        """Validate that existing analysis has proper INVEST data."""
        if not analysis.has_invest_analysis():
            return False
        
        return analysis.validate_invest_scores()
    
    def needs_invest_reanalysis(self, story: Story, existing_analysis: Optional[Analysis]) -> bool:
        """Determine if story needs INVEST reanalysis."""
        if not existing_analysis:
            return True
        
        # Check if analysis has INVEST data
        if not existing_analysis.has_invest_analysis():
            return True
        
        # Check if acceptance criteria status changed
        current_has_criteria = self._has_acceptance_criteria(story)
        if current_has_criteria != existing_analysis.has_acceptance_criteria:
            return True
        
        # Check if story content changed significantly
        if story.has_content_changed():
            return True
        
        return False