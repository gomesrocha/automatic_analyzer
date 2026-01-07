"""INVEST scoring engine for calculating final story scores."""

import logging
from typing import Dict, Any

from app.domain.entities import Story
from app.application.invest_validator import INVESTScores

logger = logging.getLogger(__name__)


class INVESTScoringEngine:
    """Calculates final scores based on INVEST criteria."""
    
    # Weights for each INVEST criterion
    INVEST_WEIGHTS = {
        'independent': 0.15,
        'negotiable': 0.10,
        'valuable': 0.20,
        'estimable': 0.15,
        'small': 0.15,
        'testable': 0.25  # Higher weight for testability
    }
    
    # Penalty thresholds
    MAX_SCORE_WITHOUT_CRITERIA = 2  # Maximum score for stories without acceptance criteria
    CRITICAL_TESTABLE_THRESHOLD = 1  # Testable score that triggers severe penalty
    MULTIPLE_LOW_SCORES_THRESHOLD = 3  # Number of low scores that trigger penalty
    LOW_SCORE_THRESHOLD = 2  # What constitutes a "low" score
    
    def calculate_score(self, invest_scores: INVESTScores, story: Story) -> int:
        """Calculate final score with INVEST weighting and penalties."""
        
        logger.debug(
            f"Calculating INVEST score for story {story.id}",
            extra={
                "story_id": story.id,
                "invest_scores": invest_scores.to_dict(),
                "story_title_length": len(story.title)
            }
        )
        
        # Calculate weighted average
        weighted_sum = (
            invest_scores.independent * self.INVEST_WEIGHTS['independent'] +
            invest_scores.negotiable * self.INVEST_WEIGHTS['negotiable'] +
            invest_scores.valuable * self.INVEST_WEIGHTS['valuable'] +
            invest_scores.estimable * self.INVEST_WEIGHTS['estimable'] +
            invest_scores.small * self.INVEST_WEIGHTS['small'] +
            invest_scores.testable * self.INVEST_WEIGHTS['testable']
        )
        
        logger.debug(
            f"Weighted INVEST average: {weighted_sum:.2f}",
            extra={
                "story_id": story.id,
                "weighted_average": weighted_sum
            }
        )
        
        # Apply penalties
        final_score = self._apply_penalties(weighted_sum, invest_scores, story)
        
        # Round to integer between 1-5
        final_score_int = max(1, min(5, round(final_score)))
        
        logger.info(
            f"Final INVEST score calculated for story {story.id}: {final_score_int}",
            extra={
                "story_id": story.id,
                "weighted_average": weighted_sum,
                "final_score": final_score_int,
                "penalties_applied": final_score != weighted_sum
            }
        )
        
        return final_score_int
    
    def _apply_penalties(self, base_score: float, invest_scores: INVESTScores, story: Story) -> float:
        """Apply penalties for critical issues."""
        
        penalties_applied = []
        
        # Severe penalty if testable score is very low (indicates no acceptance criteria)
        if invest_scores.testable <= self.CRITICAL_TESTABLE_THRESHOLD:
            base_score = min(base_score, self.MAX_SCORE_WITHOUT_CRITERIA)
            penalties_applied.append("critical_testability")
            logger.debug(
                f"Applied critical testability penalty to story {story.id}",
                extra={
                    "story_id": story.id,
                    "testable_score": invest_scores.testable,
                    "capped_score": self.MAX_SCORE_WITHOUT_CRITERIA
                }
            )
        
        # Penalty for very large stories (title length as proxy for complexity)
        if len(story.title) > 100:
            base_score *= 0.9
            penalties_applied.append("large_story_title")
            logger.debug(
                f"Applied large story penalty to story {story.id}",
                extra={
                    "story_id": story.id,
                    "title_length": len(story.title)
                }
            )
        
        # Penalty if description is missing or very short
        if not story.description or len(story.description.strip()) < 20:
            base_score *= 0.95
            penalties_applied.append("insufficient_description")
        
        # Penalty if multiple criteria are very low
        low_scores = sum(1 for score in [
            invest_scores.independent,
            invest_scores.negotiable,
            invest_scores.valuable,
            invest_scores.estimable,
            invest_scores.small,
            invest_scores.testable
        ] if score <= self.LOW_SCORE_THRESHOLD)
        
        if low_scores >= self.MULTIPLE_LOW_SCORES_THRESHOLD:
            base_score *= 0.8
            penalties_applied.append("multiple_low_scores")
            logger.debug(
                f"Applied multiple low scores penalty to story {story.id}",
                extra={
                    "story_id": story.id,
                    "low_scores_count": low_scores,
                    "threshold": self.MULTIPLE_LOW_SCORES_THRESHOLD
                }
            )
        
        # Penalty for stories that seem too complex (multiple "and" in title)
        if story.title.lower().count(' and ') >= 2:
            base_score *= 0.9
            penalties_applied.append("complex_title")
        
        # Bonus for well-structured acceptance criteria
        if story.acceptance_criteria and len(story.acceptance_criteria) > 50:
            # Check for structured criteria (Given/When/Then, bullet points, etc.)
            criteria_lower = story.acceptance_criteria.lower()
            has_structure = any([
                'given' in criteria_lower and 'when' in criteria_lower and 'then' in criteria_lower,
                story.acceptance_criteria.count('\n') >= 2,
                story.acceptance_criteria.count('-') >= 2 or story.acceptance_criteria.count('*') >= 2
            ])
            
            if has_structure and invest_scores.testable >= 4:
                base_score *= 1.05  # Small bonus for well-structured criteria
                penalties_applied.append("structured_criteria_bonus")
        
        if penalties_applied:
            logger.debug(
                f"Penalties applied to story {story.id}: {penalties_applied}",
                extra={
                    "story_id": story.id,
                    "penalties": penalties_applied
                }
            )
        
        return base_score
    
    def get_score_breakdown(self, invest_scores: INVESTScores, story: Story) -> Dict[str, Any]:
        """Get detailed score breakdown for analysis."""
        
        # Calculate individual contributions
        contributions = {
            'independent': invest_scores.independent * self.INVEST_WEIGHTS['independent'],
            'negotiable': invest_scores.negotiable * self.INVEST_WEIGHTS['negotiable'],
            'valuable': invest_scores.valuable * self.INVEST_WEIGHTS['valuable'],
            'estimable': invest_scores.estimable * self.INVEST_WEIGHTS['estimable'],
            'small': invest_scores.small * self.INVEST_WEIGHTS['small'],
            'testable': invest_scores.testable * self.INVEST_WEIGHTS['testable']
        }
        
        weighted_sum = sum(contributions.values())
        final_score = self._apply_penalties(weighted_sum, invest_scores, story)
        
        # Identify applied penalties
        penalties = []
        if invest_scores.testable <= self.CRITICAL_TESTABLE_THRESHOLD:
            penalties.append("critical_testability")
        if len(story.title) > 100:
            penalties.append("large_story")
        if not story.description or len(story.description.strip()) < 20:
            penalties.append("insufficient_description")
        
        low_scores_count = sum(1 for score in invest_scores.to_dict().values() 
                              if score <= self.LOW_SCORE_THRESHOLD)
        if low_scores_count >= self.MULTIPLE_LOW_SCORES_THRESHOLD:
            penalties.append("multiple_low_scores")
        
        return {
            'invest_scores': invest_scores.to_dict(),
            'weights': self.INVEST_WEIGHTS,
            'contributions': contributions,
            'weighted_average': weighted_sum,
            'penalties_applied': penalties,
            'final_score': round(final_score),
            'score_capped': final_score != weighted_sum
        }
    
    def validate_scoring_config(self) -> bool:
        """Validate that scoring configuration is correct."""
        
        # Check that weights sum to 1.0
        total_weight = sum(self.INVEST_WEIGHTS.values())
        if abs(total_weight - 1.0) > 0.001:
            logger.error(
                f"INVEST weights do not sum to 1.0: {total_weight}",
                extra={"weights": self.INVEST_WEIGHTS}
            )
            return False
        
        # Check that all required weights are present
        required_criteria = ['independent', 'negotiable', 'valuable', 'estimable', 'small', 'testable']
        for criterion in required_criteria:
            if criterion not in self.INVEST_WEIGHTS:
                logger.error(
                    f"Missing weight for INVEST criterion: {criterion}",
                    extra={"weights": self.INVEST_WEIGHTS}
                )
                return False
        
        return True
    
    def get_quality_recommendations(self, invest_scores: INVESTScores, story: Story) -> list:
        """Generate specific recommendations based on INVEST scores."""
        
        recommendations = []
        
        # Check each INVEST criterion
        if invest_scores.independent <= 2:
            recommendations.append(
                "Consider reducing dependencies on other stories or external systems to improve independence."
            )
        
        if invest_scores.negotiable <= 2:
            recommendations.append(
                "Add more flexibility in requirements to allow for negotiation during development."
            )
        
        if invest_scores.valuable <= 2:
            recommendations.append(
                "Clarify the business value and user benefit this story provides."
            )
        
        if invest_scores.estimable <= 2:
            recommendations.append(
                "Provide more technical details and clarify requirements to improve estimability."
            )
        
        if invest_scores.small <= 2:
            recommendations.append(
                "Consider breaking this story into smaller, more manageable pieces."
            )
        
        if invest_scores.testable <= 2:
            recommendations.append(
                "Add clear, specific acceptance criteria with testable conditions."
            )
        
        # Story-specific recommendations
        if not story.acceptance_criteria or len(story.acceptance_criteria.strip()) < 10:
            recommendations.append(
                "CRITICAL: Add detailed acceptance criteria to make this story testable."
            )
        
        if not story.description or len(story.description.strip()) < 20:
            recommendations.append(
                "Add a more detailed description explaining the user need and context."
            )
        
        if len(story.title) > 100:
            recommendations.append(
                "Consider shortening the title and moving details to the description."
            )
        
        return recommendations