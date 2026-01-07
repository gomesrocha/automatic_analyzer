"""Parser for extracting structured data from analysis responses."""

import json
import logging
import re
from typing import Dict, Optional

from app.domain.exceptions import AnalysisParsingError
from app.domain.value_objects import AnalysisComponents

logger = logging.getLogger(__name__)


class AnalysisParser:
    """Parses AI-generated analysis responses into structured components."""
    
    def __init__(self):
        self.patterns = self._compile_patterns()
    
    def _compile_patterns(self) -> Dict[str, re.Pattern]:
        """Compile regex patterns for parsing analysis sections."""
        return {
            "overall_score": re.compile(
                r"OVERALL_SCORE:\s*(\d+)",
                re.IGNORECASE | re.MULTILINE
            ),
            "invest_section": re.compile(
                r"INVEST_ANALYSIS:(.*?)(?=SMART_ANALYSIS:|FEASIBILITY_ANALYSIS:|TESTABILITY_ANALYSIS:|ACCEPTANCE_CRITERIA|RECOMMENDATIONS:|$)",
                re.IGNORECASE | re.DOTALL
            ),
            "smart_section": re.compile(
                r"SMART_ANALYSIS:(.*?)(?=FEASIBILITY_ANALYSIS:|TESTABILITY_ANALYSIS:|ACCEPTANCE_CRITERIA|RECOMMENDATIONS:|$)",
                re.IGNORECASE | re.DOTALL
            ),
            "feasibility_section": re.compile(
                r"FEASIBILITY_ANALYSIS:(.*?)(?=TESTABILITY_ANALYSIS:|ACCEPTANCE_CRITERIA|RECOMMENDATIONS:|$)",
                re.IGNORECASE | re.DOTALL
            ),
            "testability_section": re.compile(
                r"TESTABILITY_ANALYSIS:(.*?)(?=ACCEPTANCE_CRITERIA|RECOMMENDATIONS:|$)",
                re.IGNORECASE | re.DOTALL
            ),
            "acceptance_criteria_section": re.compile(
                r"ACCEPTANCE_CRITERIA_ANALYSIS:(.*?)(?=RECOMMENDATIONS:|CRITICAL_ISSUES:|$)",
                re.IGNORECASE | re.DOTALL
            ),
            "recommendations": re.compile(
                r"RECOMMENDATIONS:(.*?)(?=CRITICAL_ISSUES:|$)",
                re.IGNORECASE | re.DOTALL
            ),
            "critical_issues": re.compile(
                r"CRITICAL_ISSUES:(.*?)$",
                re.IGNORECASE | re.DOTALL
            ),
            "rating_pattern": re.compile(
                r"(\w+):\s*.*?(\d+)(?:/5)?",
                re.IGNORECASE
            ),
            "invest_score_pattern": re.compile(
                r"(INDEPENDENT|NEGOTIABLE|VALUABLE|ESTIMABLE|SMALL|TESTABLE).*?Score:\s*(\d+)",
                re.IGNORECASE | re.DOTALL
            ),
            "has_criteria_pattern": re.compile(
                r"Has\s+Acceptance\s+Criteria:\s*(Yes|No)",
                re.IGNORECASE
            )
        }
    
    def parse_analysis_response(self, response_text: str) -> AnalysisComponents:
        """Parse analysis response into structured components."""
        if not response_text or not response_text.strip():
            raise AnalysisParsingError("Empty analysis response")
        
        try:
            # Extract overall score
            overall_score = self._extract_overall_score(response_text)
            
            # Extract and parse sections
            smart_analysis = self._extract_smart_analysis(response_text)
            feasibility_analysis = self._extract_feasibility_analysis(response_text)
            testability_analysis = self._extract_testability_analysis(response_text)
            
            components = AnalysisComponents(
                overall_score=overall_score,
                smart_analysis=smart_analysis,
                feasibility_analysis=feasibility_analysis,
                testability_analysis=testability_analysis,
                raw_text=response_text
            )
            
            logger.info(
                "Successfully parsed analysis response",
                extra={
                    "overall_score": overall_score,
                    "has_smart": bool(smart_analysis),
                    "has_feasibility": bool(feasibility_analysis),
                    "has_testability": bool(testability_analysis),
                    "response_length": len(response_text)
                }
            )
            
            return components
            
        except Exception as e:
            logger.warning(
                f"Failed to parse analysis response: {e}",
                extra={
                    "error": str(e),
                    "response_preview": response_text[:200]
                }
            )
            
            # Return fallback with raw text
            return AnalysisComponents(
                overall_score=None,
                smart_analysis=None,
                feasibility_analysis=None,
                testability_analysis=None,
                raw_text=response_text
            )
    
    def parse_invest_analysis(self, response_text: str) -> Dict:
        """Parse INVEST analysis from LLM response."""
        if not response_text or not response_text.strip():
            raise AnalysisParsingError("Empty INVEST analysis response")
        
        try:
            # Extract INVEST scores
            invest_scores = self._extract_invest_scores(response_text)
            
            # Extract overall assessment
            overall_score = self._extract_overall_score(response_text)
            
            # Check for acceptance criteria status
            has_criteria = self._extract_acceptance_criteria_status(response_text)
            
            # Extract recommendations
            recommendations = self.extract_recommendations(response_text)
            
            # Extract critical issues
            critical_issues = self._extract_critical_issues(response_text)
            
            result = {
                'invest_scores': invest_scores,
                'overall_score': overall_score,
                'has_acceptance_criteria': has_criteria,
                'recommendations': recommendations,
                'critical_issues': critical_issues,
                'raw_analysis': response_text
            }
            
            logger.info(
                "Successfully parsed INVEST analysis",
                extra={
                    "invest_scores": invest_scores,
                    "overall_score": overall_score,
                    "has_criteria": has_criteria,
                    "response_length": len(response_text)
                }
            )
            
            return result
            
        except Exception as e:
            logger.error(
                f"Failed to parse INVEST analysis: {e}",
                extra={
                    "error": str(e),
                    "response_preview": response_text[:200]
                }
            )
            
            # Return fallback with minimal data
            return {
                'invest_scores': {
                    'independent': 1, 'negotiable': 1, 'valuable': 1,
                    'estimable': 1, 'small': 1, 'testable': 1
                },
                'overall_score': 1,
                'has_acceptance_criteria': False,
                'recommendations': "Failed to parse analysis response",
                'critical_issues': "Analysis parsing error",
                'raw_analysis': response_text
            }
    
    def _extract_overall_score(self, text: str) -> Optional[int]:
        """Extract overall score from response."""
        match = self.patterns["overall_score"].search(text)
        if match:
            try:
                score = int(match.group(1))
                if 1 <= score <= 5:
                    return score
                else:
                    logger.warning(f"Overall score {score} out of valid range (1-5)")
            except ValueError:
                logger.warning(f"Invalid overall score format: {match.group(1)}")
        
        return None
    
    def _extract_smart_analysis(self, text: str) -> Optional[Dict]:
        """Extract and parse SMART analysis section."""
        match = self.patterns["smart_section"].search(text)
        if not match:
            return None
        
        smart_text = match.group(1).strip()
        return self._parse_analysis_section(smart_text, [
            "specific", "measurable", "achievable", "relevant", "time_bound"
        ])
    
    def _extract_feasibility_analysis(self, text: str) -> Optional[Dict]:
        """Extract and parse feasibility analysis section."""
        match = self.patterns["feasibility_section"].search(text)
        if not match:
            return None
        
        feasibility_text = match.group(1).strip()
        return self._parse_analysis_section(feasibility_text, [
            "technical_complexity", "resource_requirements", "dependencies",
            "risk_level", "implementation_confidence"
        ])
    
    def _extract_testability_analysis(self, text: str) -> Optional[Dict]:
        """Extract and parse testability analysis section."""
        match = self.patterns["testability_section"].search(text)
        if not match:
            return None
        
        testability_text = match.group(1).strip()
        return self._parse_analysis_section(testability_text, [
            "test_clarity", "automation_potential", "coverage_completeness",
            "verification_methods", "quality_assurance"
        ])
    
    def _parse_analysis_section(self, section_text: str, expected_fields: list) -> Dict:
        """Parse a section of analysis into structured data."""
        result = {}
        
        # Extract ratings using pattern matching
        for match in self.patterns["rating_pattern"].finditer(section_text):
            field_name = match.group(1).lower().replace(" ", "_")
            try:
                rating = int(match.group(2))
                if 1 <= rating <= 5:
                    result[field_name] = rating
            except ValueError:
                continue
        
        # Extract text explanations
        lines = section_text.split('\n')
        current_field = None
        current_text = []
        
        for line in lines:
            line = line.strip()
            if not line or line.startswith('-'):
                continue
            
            # Check if line starts a new field
            field_match = re.match(r'^(\w+(?:_\w+)*):', line, re.IGNORECASE)
            if field_match:
                # Save previous field
                if current_field and current_text:
                    result[f"{current_field}_explanation"] = " ".join(current_text).strip()
                
                # Start new field
                current_field = field_match.group(1).lower().replace(" ", "_")
                current_text = [line[len(field_match.group(0)):].strip()]
            elif current_field:
                current_text.append(line)
        
        # Save last field
        if current_field and current_text:
            result[f"{current_field}_explanation"] = " ".join(current_text).strip()
        
        # Ensure we have at least some data
        if not result:
            result["raw_text"] = section_text
        
        return result
    
    def _extract_invest_scores(self, text: str) -> Dict[str, int]:
        """Extract individual INVEST scores from response."""
        scores = {}
        
        # Use specific pattern for INVEST scores
        for match in self.patterns["invest_score_pattern"].finditer(text):
            criterion = match.group(1).lower()
            try:
                score = int(match.group(2))
                # Validate score range
                scores[criterion] = max(1, min(5, score))
            except ValueError:
                scores[criterion] = 1  # Default to poor if parsing fails
        
        # Ensure all INVEST criteria are present
        invest_criteria = ['independent', 'negotiable', 'valuable', 'estimable', 'small', 'testable']
        for criterion in invest_criteria:
            if criterion not in scores:
                scores[criterion] = 1  # Default to poor if not found
                logger.warning(
                    f"Could not extract {criterion} score from INVEST response",
                    extra={"criterion": criterion, "response_preview": text[:200]}
                )
        
        return scores
    
    def _extract_acceptance_criteria_status(self, text: str) -> bool:
        """Extract acceptance criteria status from response."""
        match = self.patterns["has_criteria_pattern"].search(text)
        if match:
            return match.group(1).lower() == "yes"
        
        # Fallback: look for other indicators
        criteria_indicators = [
            r"has\s+acceptance\s+criteria:\s*true",
            r"acceptance\s+criteria:\s*present",
            r"criteria\s+quality:\s*(good|excellent)",
        ]
        
        for pattern in criteria_indicators:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        
        # Default to False if not found
        return False
    
    def _extract_critical_issues(self, text: str) -> Optional[str]:
        """Extract critical issues from response."""
        match = self.patterns["critical_issues"].search(text)
        if match:
            issues = match.group(1).strip()
            if issues and issues.lower() not in ["none", "no issues", "n/a"]:
                return issues
        
        return None
    
    def extract_recommendations(self, text: str) -> Optional[str]:
        """Extract recommendations from response."""
        match = self.patterns["recommendations"].search(text)
        if match:
            recommendations = match.group(1).strip()
            if recommendations:
                return recommendations
        
        return None
    
    def validate_invest_parsing(self, invest_data: Dict) -> float:
        """Validate INVEST parsing completeness (0.0 to 1.0)."""
        total_fields = 6  # 6 INVEST criteria
        parsed_fields = 0
        
        invest_scores = invest_data.get('invest_scores', {})
        required_criteria = ['independent', 'negotiable', 'valuable', 'estimable', 'small', 'testable']
        
        for criterion in required_criteria:
            if criterion in invest_scores and isinstance(invest_scores[criterion], int):
                if 1 <= invest_scores[criterion] <= 5:
                    parsed_fields += 1
        
        completeness = parsed_fields / total_fields
        
        logger.debug(
            f"INVEST parsing completeness: {completeness:.2%}",
            extra={
                "parsed_fields": parsed_fields,
                "total_fields": total_fields,
                "completeness": completeness,
                "invest_scores": invest_scores
            }
        )
        
        return completeness
    
    def validate_parsing_completeness(self, components: AnalysisComponents) -> float:
        """Calculate parsing completeness score (0.0 to 1.0)."""
        total_fields = 4  # overall_score, smart, feasibility, testability
        parsed_fields = 0
        
        if components.overall_score is not None:
            parsed_fields += 1
        
        if components.smart_analysis:
            parsed_fields += 1
        
        if components.feasibility_analysis:
            parsed_fields += 1
        
        if components.testability_analysis:
            parsed_fields += 1
        
        completeness = parsed_fields / total_fields
        
        logger.debug(
            f"Parsing completeness: {completeness:.2%}",
            extra={
                "parsed_fields": parsed_fields,
                "total_fields": total_fields,
                "completeness": completeness
            }
        )
        
        return completeness
    
    def create_fallback_invest_analysis(self, story_title: str, has_criteria: bool = False) -> Dict:
        """Create fallback INVEST analysis when parsing fails."""
        # Assign low scores but differentiate based on available information
        base_score = 2 if has_criteria else 1
        
        return {
            'invest_scores': {
                'independent': base_score,
                'negotiable': base_score,
                'valuable': base_score,
                'estimable': max(1, base_score - 1),  # Harder to estimate without good analysis
                'small': base_score,
                'testable': 1 if not has_criteria else base_score
            },
            'overall_score': base_score,
            'has_acceptance_criteria': has_criteria,
            'recommendations': "Analysis parsing failed. Please review story manually and ensure it has clear acceptance criteria.",
            'critical_issues': "Unable to perform automated analysis",
            'raw_analysis': f"Fallback analysis for: {story_title}"
        }