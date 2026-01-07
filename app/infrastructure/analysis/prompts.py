"""Prompt generation for story analysis."""

import logging
from typing import Optional

logger = logging.getLogger(__name__)


class AnalysisPromptGenerator:
    """Generates structured prompts for story analysis."""
    
    def __init__(self):
        self.base_template = self._load_base_template()
    
    def _load_base_template(self) -> str:
        """Load the base analysis prompt template."""
        return """
You are an expert product analyst specializing in INVEST criteria and user story quality assessment.

USER STORY:
Title: {title}
Description: {description}
Acceptance Criteria: {acceptance_criteria}

Analyze this user story using INVEST criteria and provide a comprehensive assessment in the following structured format:

OVERALL_SCORE: [Rate from 1-5, where 1=Poor, 2=Below Average, 3=Average, 4=Good, 5=Excellent]

INVEST_ANALYSIS:
Rate each criterion from 1-5 (1=Poor, 2=Below Average, 3=Average, 4=Good, 5=Excellent)

INDEPENDENT: [Can this story be developed independently of other stories?]
- Score: [1-5]
- Explanation: [Consider dependencies on other features, teams, or external systems]

NEGOTIABLE: [Can the scope and implementation details be discussed and adjusted?]
- Score: [1-5]
- Explanation: [Consider if requirements are too rigid or allow for flexibility]

VALUABLE: [Does this story provide clear business value to users or stakeholders?]
- Score: [1-5]
- Explanation: [Consider user benefit, business impact, and stakeholder value]

ESTIMABLE: [Can the development effort be reasonably estimated?]
- Score: [1-5]
- Explanation: [Consider clarity of requirements, technical complexity, and unknowns]

SMALL: [Is this story appropriately sized for a single iteration?]
- Score: [1-5]
- Explanation: [Consider scope, complexity, and development time]

TESTABLE: [Can this story be tested with clear pass/fail criteria?]
- Score: [1-5]
- Explanation: [CRITICAL: Stories without acceptance criteria automatically score 1. Consider clarity and completeness of acceptance criteria]

SMART_ANALYSIS:
- Specific: [Is the story specific and clear? Rate 1-5 and explain]
- Measurable: [Are success criteria measurable? Rate 1-5 and explain]
- Achievable: [Is the story achievable with current resources? Rate 1-5 and explain]
- Relevant: [Is the story relevant to business goals? Rate 1-5 and explain]
- Time-bound: [Are there clear time constraints or priorities? Rate 1-5 and explain]

FEASIBILITY_ANALYSIS:
- Technical_Complexity: [Rate 1-5 where 1=Very Simple, 5=Very Complex]
- Resource_Requirements: [Rate 1-5 where 1=Minimal, 5=Extensive]
- Dependencies: [Rate 1-5 where 1=No Dependencies, 5=Many Dependencies]
- Risk_Level: [Rate 1-5 where 1=Low Risk, 5=High Risk]
- Implementation_Confidence: [Rate 1-5 where 1=Low Confidence, 5=High Confidence]

TESTABILITY_ANALYSIS:
- Test_Clarity: [How clear are the testing requirements? Rate 1-5]
- Automation_Potential: [How easily can this be automated? Rate 1-5]
- Coverage_Completeness: [How complete are the test scenarios? Rate 1-5]
- Verification_Methods: [How clear are verification methods? Rate 1-5]
- Quality_Assurance: [Overall QA readiness? Rate 1-5]

ACCEPTANCE_CRITERIA_ASSESSMENT:
- Has_Acceptance_Criteria: [Yes/No - Are acceptance criteria present and meaningful?]
- Criteria_Quality: [Poor/Fair/Good/Excellent - Quality of acceptance criteria]
- Testability_Impact: [How do the criteria affect testing capability?]
- Improvement_Needed: [What improvements are needed for the criteria?]

RECOMMENDATIONS:
[Provide specific, actionable recommendations for improving this user story, prioritizing INVEST criteria gaps]

CRITICAL_ISSUES:
[List any critical issues that prevent this story from being ready for development]

Please ensure your response follows this exact format with clear section headers and numerical ratings.
        """.strip()
    
    def generate_analysis_prompt(
        self,
        title: str,
        description: Optional[str] = None,
        acceptance_criteria: Optional[str] = None
    ) -> str:
        """Generate analysis prompt for a user story."""
        # Clean and prepare inputs
        title = (title or "").strip()
        description = (description or "No description provided").strip()
        acceptance_criteria = (acceptance_criteria or "No acceptance criteria provided").strip()
        
        # Validate inputs
        if not title:
            raise ValueError("Story title is required for analysis")
        
        # Generate prompt
        prompt = self.base_template.format(
            title=title,
            description=description,
            acceptance_criteria=acceptance_criteria
        )
        
        logger.debug(
            "Generated analysis prompt",
            extra={
                "title_length": len(title),
                "description_length": len(description),
                "criteria_length": len(acceptance_criteria),
                "prompt_length": len(prompt)
            }
        )
        
        return prompt
    
    def generate_invest_prompt(
        self,
        title: str,
        description: Optional[str] = None,
        acceptance_criteria: Optional[str] = None
    ) -> str:
        """Generate INVEST-focused analysis prompt for a user story."""
        # Clean and prepare inputs
        title = (title or "").strip()
        description = (description or "No description provided").strip()
        acceptance_criteria = (acceptance_criteria or "No acceptance criteria provided").strip()
        
        # Validate inputs
        if not title:
            raise ValueError("Story title is required for INVEST analysis")
        
        # Check if acceptance criteria are missing for penalty warning
        has_criteria = acceptance_criteria != "No acceptance criteria provided" and len(acceptance_criteria.strip()) > 10
        
        invest_template = """
You are an expert product analyst specializing in INVEST criteria for user stories.

USER STORY:
Title: {title}
Description: {description}
Acceptance Criteria: {acceptance_criteria}

{penalty_warning}

Analyze this user story using INVEST criteria. Rate each criterion from 1-5 (1=Poor, 2=Below Average, 3=Average, 4=Good, 5=Excellent).

INVEST_ANALYSIS:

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
- Overall INVEST Score: [calculated average of all scores]
- Critical Issues: [list any major problems that prevent development]
- Recommendations: [specific improvements needed, prioritize acceptance criteria if missing]

ACCEPTANCE_CRITERIA_ANALYSIS:
- Has Acceptance Criteria: [Yes/No]
- Criteria Quality: [Poor/Fair/Good/Excellent]
- Testability Impact: [how criteria affect testing capability]
- Required Improvements: [what needs to be added or improved]

Please provide numerical scores for each INVEST criterion and detailed explanations.
        """.strip()
        
        # Add penalty warning if no acceptance criteria
        penalty_warning = ""
        if not has_criteria:
            penalty_warning = """
⚠️  WARNING: This story appears to lack meaningful acceptance criteria.
Stories without clear acceptance criteria will automatically receive a maximum overall score of 2 (Poor).
The TESTABLE criterion will be scored as 1 (Poor) due to lack of testable conditions.
            """.strip()
        
        # Generate prompt
        prompt = invest_template.format(
            title=title,
            description=description,
            acceptance_criteria=acceptance_criteria,
            penalty_warning=penalty_warning
        )
        
        logger.debug(
            "Generated INVEST analysis prompt",
            extra={
                "title_length": len(title),
                "description_length": len(description),
                "criteria_length": len(acceptance_criteria),
                "has_criteria": has_criteria,
                "prompt_length": len(prompt)
            }
        )
        
        return prompt
    
    def generate_reanalysis_prompt(
        self,
        title: str,
        description: Optional[str] = None,
        acceptance_criteria: Optional[str] = None,
        previous_analysis: Optional[str] = None
    ) -> str:
        """Generate prompt for reanalysis with context from previous analysis."""
        base_prompt = self.generate_analysis_prompt(title, description, acceptance_criteria)
        
        if previous_analysis:
            reanalysis_context = f"""
            
PREVIOUS ANALYSIS CONTEXT:
{previous_analysis[:1000]}...  # Truncate to avoid token limits

Please provide a fresh analysis while being aware of the previous assessment. Focus on any changes or new insights.
            """
            prompt = base_prompt + reanalysis_context
        else:
            prompt = base_prompt
        
        logger.debug(
            "Generated reanalysis prompt",
            extra={
                "has_previous_analysis": bool(previous_analysis),
                "prompt_length": len(prompt)
            }
        )
        
        return prompt
    
    def generate_batch_analysis_prompt(self, stories: list) -> str:
        """Generate prompt for analyzing multiple stories in batch."""
        if not stories:
            raise ValueError("At least one story is required for batch analysis")
        
        if len(stories) > 5:
            raise ValueError("Batch analysis limited to 5 stories maximum")
        
        prompt_parts = [
            "You are an expert product analyst. Analyze the following user stories and provide assessments for each.",
            "",
            "Please analyze each story using the same structured format and provide comparative insights.",
            ""
        ]
        
        for i, story in enumerate(stories, 1):
            title = story.get("title", "").strip()
            description = story.get("description", "No description provided").strip()
            acceptance_criteria = story.get("acceptance_criteria", "No acceptance criteria provided").strip()
            
            prompt_parts.extend([
                f"STORY {i}:",
                f"Title: {title}",
                f"Description: {description}",
                f"Acceptance Criteria: {acceptance_criteria}",
                ""
            ])
        
        prompt_parts.extend([
            "For each story, provide the analysis in this format:",
            "STORY_X_ANALYSIS:",
            "OVERALL_SCORE: [1-5]",
            "SMART_ANALYSIS: [detailed assessment]",
            "FEASIBILITY_ANALYSIS: [detailed assessment]",
            "TESTABILITY_ANALYSIS: [detailed assessment]",
            "RECOMMENDATIONS: [specific recommendations]",
            "",
            "COMPARATIVE_INSIGHTS:",
            "[Provide insights comparing the stories and their relative quality/complexity]"
        ])
        
        prompt = "\n".join(prompt_parts)
        
        logger.debug(
            "Generated batch analysis prompt",
            extra={
                "story_count": len(stories),
                "prompt_length": len(prompt)
            }
        )
        
        return prompt