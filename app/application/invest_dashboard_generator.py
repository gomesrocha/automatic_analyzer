"""INVEST Dashboard Generator for creating executive dashboards with INVEST metrics."""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from dataclasses import dataclass

from app.domain.entities import Project, Analysis
from app.domain.invest_value_objects import QualityLevel
from app.infrastructure.persistence.repositories import (
    AnalysisRepository,
    FeatureRepository,
    ProjectRepository,
    StoryRepository
)

logger = logging.getLogger(__name__)


@dataclass
class INVESTDashboardData:
    """Data structure for INVEST dashboard."""
    project_summary: Dict
    invest_overview: Dict
    quality_trends: Dict
    feature_breakdown: List[Dict]
    problem_areas: List[Dict]
    recommendations: List[str]
    generated_at: str


class INVESTDashboardGenerator:
    """Generates executive dashboards with INVEST metrics and insights."""
    
    def __init__(
        self,
        project_repository: ProjectRepository,
        story_repository: StoryRepository,
        analysis_repository: AnalysisRepository,
        feature_repository: FeatureRepository
    ):
        self.project_repository = project_repository
        self.story_repository = story_repository
        self.analysis_repository = analysis_repository
        self.feature_repository = feature_repository
    
    async def generate_project_dashboard(self, project_id: int) -> INVESTDashboardData:
        """Generate comprehensive INVEST dashboard for a project."""
        
        logger.info(f"Generating INVEST dashboard for project {project_id}")
        
        try:
            # Get project
            project = await self.project_repository.get_by_id(project_id)
            if not project:
                raise ValueError(f"Project {project_id} not found")
            
            # Get all stories and analyses
            stories = await self.story_repository.get_by_project(project_id)
            
            # Generate dashboard sections
            project_summary = await self._generate_project_summary(project, stories)
            invest_overview = await self._generate_invest_overview(stories)
            quality_trends = await self._generate_quality_trends(project_id)
            feature_breakdown = await self._generate_feature_breakdown(project_id)
            problem_areas = await self._identify_problem_areas(stories)
            recommendations = await self._generate_recommendations(invest_overview, problem_areas)
            
            return INVESTDashboardData(
                project_summary=project_summary,
                invest_overview=invest_overview,
                quality_trends=quality_trends,
                feature_breakdown=feature_breakdown,
                problem_areas=problem_areas,
                recommendations=recommendations,
                generated_at=datetime.utcnow().isoformat()
            )
            
        except Exception as e:
            logger.error(f"Failed to generate INVEST dashboard for project {project_id}: {e}")
            raise
    
    async def _generate_project_summary(self, project: Project, stories: List) -> Dict:
        """Generate high-level project summary."""
        
        total_stories = len(stories)
        analyzed_stories = 0
        stories_with_invest = 0
        
        for story in stories:
            latest_analysis = await self.analysis_repository.get_latest_by_story(story.id)
            if latest_analysis:
                analyzed_stories += 1
                if latest_analysis.has_invest_analysis():
                    stories_with_invest += 1
        
        return {
            "project_id": project.id,
            "project_name": project.name,
            "total_stories": total_stories,
            "analyzed_stories": analyzed_stories,
            "stories_with_invest": stories_with_invest,
            "analysis_coverage": round(analyzed_stories / total_stories, 3) if total_stories > 0 else 0,
            "invest_coverage": round(stories_with_invest / total_stories, 3) if total_stories > 0 else 0
        }
    
    async def _generate_invest_overview(self, stories: List) -> Dict:
        """Generate INVEST criteria overview with aggregated metrics."""
        
        invest_scores_sum = {
            'independent': 0, 'negotiable': 0, 'valuable': 0,
            'estimable': 0, 'small': 0, 'testable': 0
        }
        invest_scores_count = {
            'independent': 0, 'negotiable': 0, 'valuable': 0,
            'estimable': 0, 'small': 0, 'testable': 0
        }
        
        quality_distribution = {
            'excellent': 0, 'good': 0, 'average': 0, 'poor': 0, 'critical': 0
        }
        
        stories_without_criteria = 0
        penalty_reasons = {}
        
        for story in stories:
            latest_analysis = await self.analysis_repository.get_latest_by_story(story.id)
            
            if latest_analysis and latest_analysis.has_invest_analysis():
                # Aggregate INVEST scores
                invest_scores = latest_analysis.get_invest_scores()
                for criterion, score in invest_scores.items():
                    if score is not None:
                        invest_scores_sum[criterion] += score
                        invest_scores_count[criterion] += 1
                
                # Count quality levels
                quality_level = latest_analysis.get_quality_level()
                if quality_level in quality_distribution:
                    quality_distribution[quality_level] += 1
                
                # Track acceptance criteria issues
                if not latest_analysis.has_acceptance_criteria:
                    stories_without_criteria += 1
                
                # Track penalty reasons
                if latest_analysis.penalty_reason:
                    penalty_reasons[latest_analysis.penalty_reason] = penalty_reasons.get(
                        latest_analysis.penalty_reason, 0
                    ) + 1
        
        # Calculate averages
        avg_invest_scores = {}
        for criterion in invest_scores_sum:
            if invest_scores_count[criterion] > 0:
                avg_invest_scores[criterion] = round(
                    invest_scores_sum[criterion] / invest_scores_count[criterion], 2
                )
            else:
                avg_invest_scores[criterion] = 0.0
        
        # Calculate overall INVEST health score
        overall_health = self._calculate_invest_health_score(
            avg_invest_scores, quality_distribution, stories_without_criteria, len(stories)
        )
        
        return {
            "avg_invest_scores": avg_invest_scores,
            "quality_distribution": quality_distribution,
            "stories_without_criteria": stories_without_criteria,
            "criteria_coverage": round((len(stories) - stories_without_criteria) / len(stories), 3) if stories else 0,
            "penalty_reasons": penalty_reasons,
            "overall_health_score": overall_health,
            "health_status": self._get_health_status(overall_health)
        }
    
    def _calculate_invest_health_score(
        self, 
        avg_scores: Dict[str, float], 
        quality_dist: Dict[str, int], 
        stories_without_criteria: int, 
        total_stories: int
    ) -> float:
        """Calculate overall INVEST health score (0-100)."""
        
        # Weight factors
        weights = {
            'avg_scores': 0.4,      # 40% - Average INVEST scores
            'quality_dist': 0.3,    # 30% - Quality distribution
            'criteria': 0.3         # 30% - Acceptance criteria coverage
        }
        
        # Score components
        scores = {}
        
        # 1. Average INVEST scores (0-100)
        if avg_scores:
            invest_avg = sum(avg_scores.values()) / len(avg_scores)
            scores['avg_scores'] = (invest_avg / 5.0) * 100
        else:
            scores['avg_scores'] = 0
        
        # 2. Quality distribution (0-100)
        if total_stories > 0:
            excellent_good = quality_dist.get('excellent', 0) + quality_dist.get('good', 0)
            poor_critical = quality_dist.get('poor', 0) + quality_dist.get('critical', 0)
            
            # Higher score for more excellent/good stories, lower for poor/critical
            quality_score = (excellent_good / total_stories) * 100
            quality_penalty = (poor_critical / total_stories) * 50
            scores['quality_dist'] = max(0, quality_score - quality_penalty)
        else:
            scores['quality_dist'] = 0
        
        # 3. Acceptance criteria coverage (0-100)
        if total_stories > 0:
            criteria_coverage = (total_stories - stories_without_criteria) / total_stories
            scores['criteria'] = criteria_coverage * 100
        else:
            scores['criteria'] = 0
        
        # Calculate weighted average
        health_score = sum(scores[component] * weights[component] for component in scores)
        
        return round(health_score, 1)
    
    def _get_health_status(self, health_score: float) -> str:
        """Get health status based on score."""
        if health_score >= 80:
            return "excellent"
        elif health_score >= 60:
            return "good"
        elif health_score >= 40:
            return "average"
        elif health_score >= 20:
            return "poor"
        else:
            return "critical"
    
    async def _generate_quality_trends(self, project_id: int) -> Dict:
        """Generate quality trends over time."""
        
        # Get analyses from last 30 days
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=30)
        
        try:
            analyses = await self.analysis_repository.get_analyses_in_date_range(
                project_id, start_date, end_date
            )
        except:
            # Fallback if method doesn't exist
            analyses = []
        
        # Group by week
        weekly_data = {}
        
        for analysis in analyses:
            if analysis.has_invest_analysis():
                week_key = analysis.created_at.strftime("%Y-W%U")
                
                if week_key not in weekly_data:
                    weekly_data[week_key] = {
                        'week': week_key,
                        'analyses_count': 0,
                        'avg_score': 0,
                        'scores_sum': 0,
                        'stories_without_criteria': 0
                    }
                
                weekly_data[week_key]['analyses_count'] += 1
                weekly_data[week_key]['scores_sum'] += analysis.overall_score or 0
                
                if not analysis.has_acceptance_criteria:
                    weekly_data[week_key]['stories_without_criteria'] += 1
        
        # Calculate averages
        for week_data in weekly_data.values():
            if week_data['analyses_count'] > 0:
                week_data['avg_score'] = round(
                    week_data['scores_sum'] / week_data['analyses_count'], 2
                )
        
        # Sort by week
        trend_data = sorted(weekly_data.values(), key=lambda x: x['week'])
        
        return {
            "period_days": 30,
            "weekly_trends": trend_data,
            "trend_summary": self._analyze_trends(trend_data)
        }
    
    def _analyze_trends(self, trend_data: List[Dict]) -> Dict:
        """Analyze trends in the data."""
        
        if len(trend_data) < 2:
            return {"status": "insufficient_data", "message": "Need at least 2 weeks of data"}
        
        # Compare first and last weeks
        first_week = trend_data[0]
        last_week = trend_data[-1]
        
        score_change = last_week['avg_score'] - first_week['avg_score']
        
        if score_change > 0.2:
            trend_status = "improving"
        elif score_change < -0.2:
            trend_status = "declining"
        else:
            trend_status = "stable"
        
        return {
            "status": trend_status,
            "score_change": round(score_change, 2),
            "weeks_analyzed": len(trend_data),
            "message": f"Quality trend is {trend_status} over the last {len(trend_data)} weeks"
        }
    
    async def _generate_feature_breakdown(self, project_id: int) -> List[Dict]:
        """Generate breakdown by feature with INVEST metrics."""
        
        features = await self.feature_repository.get_by_project(project_id)
        feature_breakdown = []
        
        for feature in features:
            stories = await self.story_repository.get_by_feature(feature.id)
            
            if not stories:
                continue
            
            # Calculate feature metrics
            feature_metrics = {
                'feature_id': feature.id,
                'feature_name': feature.title,
                'total_stories': len(stories),
                'analyzed_stories': 0,
                'avg_score': 0,
                'quality_distribution': {'excellent': 0, 'good': 0, 'average': 0, 'poor': 0, 'critical': 0},
                'stories_without_criteria': 0,
                'avg_invest_scores': {'independent': 0, 'negotiable': 0, 'valuable': 0, 'estimable': 0, 'small': 0, 'testable': 0}
            }
            
            scores_sum = 0
            invest_sums = {criterion: 0 for criterion in feature_metrics['avg_invest_scores']}
            invest_counts = {criterion: 0 for criterion in feature_metrics['avg_invest_scores']}
            
            for story in stories:
                latest_analysis = await self.analysis_repository.get_latest_by_story(story.id)
                
                if latest_analysis and latest_analysis.has_invest_analysis():
                    feature_metrics['analyzed_stories'] += 1
                    scores_sum += latest_analysis.overall_score or 0
                    
                    # Quality distribution
                    quality_level = latest_analysis.get_quality_level()
                    if quality_level in feature_metrics['quality_distribution']:
                        feature_metrics['quality_distribution'][quality_level] += 1
                    
                    # Acceptance criteria
                    if not latest_analysis.has_acceptance_criteria:
                        feature_metrics['stories_without_criteria'] += 1
                    
                    # INVEST scores
                    invest_scores = latest_analysis.get_invest_scores()
                    for criterion, score in invest_scores.items():
                        if score is not None:
                            invest_sums[criterion] += score
                            invest_counts[criterion] += 1
            
            # Calculate averages
            if feature_metrics['analyzed_stories'] > 0:
                feature_metrics['avg_score'] = round(scores_sum / feature_metrics['analyzed_stories'], 2)
                
                for criterion in invest_sums:
                    if invest_counts[criterion] > 0:
                        feature_metrics['avg_invest_scores'][criterion] = round(
                            invest_sums[criterion] / invest_counts[criterion], 2
                        )
            
            feature_breakdown.append(feature_metrics)
        
        # Sort by average score (descending)
        feature_breakdown.sort(key=lambda x: x['avg_score'], reverse=True)
        
        return feature_breakdown
    
    async def _identify_problem_areas(self, stories: List) -> List[Dict]:
        """Identify key problem areas in the project."""
        
        problem_areas = []
        total_stories = len(stories)
        
        if total_stories == 0:
            return problem_areas
        
        # Analyze all stories
        stories_without_criteria = 0
        low_scoring_criteria = {criterion: 0 for criterion in ['independent', 'negotiable', 'valuable', 'estimable', 'small', 'testable']}
        quality_counts = {'excellent': 0, 'good': 0, 'average': 0, 'poor': 0, 'critical': 0}
        
        for story in stories:
            latest_analysis = await self.analysis_repository.get_latest_by_story(story.id)
            
            if latest_analysis and latest_analysis.has_invest_analysis():
                # Check acceptance criteria
                if not latest_analysis.has_acceptance_criteria:
                    stories_without_criteria += 1
                
                # Check low INVEST scores
                invest_scores = latest_analysis.get_invest_scores()
                for criterion, score in invest_scores.items():
                    if score is not None and score <= 2:
                        low_scoring_criteria[criterion] += 1
                
                # Check quality levels
                quality_level = latest_analysis.get_quality_level()
                if quality_level in quality_counts:
                    quality_counts[quality_level] += 1
        
        # Generate problem areas
        
        # 1. Stories without acceptance criteria
        if stories_without_criteria > 0:
            percentage = (stories_without_criteria / total_stories) * 100
            severity = "critical" if percentage > 30 else "high" if percentage > 15 else "medium"
            
            problem_areas.append({
                "type": "missing_acceptance_criteria",
                "title": "Stories Without Acceptance Criteria",
                "count": stories_without_criteria,
                "percentage": round(percentage, 1),
                "severity": severity,
                "description": f"{stories_without_criteria} stories ({percentage:.1f}%) lack acceptance criteria",
                "impact": "Reduces testability and increases development risk"
            })
        
        # 2. Low scoring INVEST criteria
        for criterion, count in low_scoring_criteria.items():
            if count > 0:
                percentage = (count / total_stories) * 100
                if percentage > 20:  # Only report if significant
                    severity = "high" if percentage > 40 else "medium"
                    
                    problem_areas.append({
                        "type": f"low_{criterion}_scores",
                        "title": f"Low {criterion.title()} Scores",
                        "count": count,
                        "percentage": round(percentage, 1),
                        "severity": severity,
                        "description": f"{count} stories ({percentage:.1f}%) have low {criterion} scores",
                        "impact": f"Stories may not be sufficiently {criterion.lower()}"
                    })
        
        # 3. Overall quality issues
        poor_critical = quality_counts['poor'] + quality_counts['critical']
        if poor_critical > 0:
            percentage = (poor_critical / total_stories) * 100
            if percentage > 25:
                severity = "critical" if percentage > 50 else "high"
                
                problem_areas.append({
                    "type": "low_quality_stories",
                    "title": "Low Quality Stories",
                    "count": poor_critical,
                    "percentage": round(percentage, 1),
                    "severity": severity,
                    "description": f"{poor_critical} stories ({percentage:.1f}%) have poor or critical quality",
                    "impact": "High risk of development issues and rework"
                })
        
        # Sort by severity and percentage
        severity_order = {"critical": 3, "high": 2, "medium": 1, "low": 0}
        problem_areas.sort(key=lambda x: (severity_order.get(x["severity"], 0), x["percentage"]), reverse=True)
        
        return problem_areas[:10]  # Top 10 issues
    
    async def _generate_recommendations(self, invest_overview: Dict, problem_areas: List[Dict]) -> List[str]:
        """Generate actionable recommendations based on analysis."""
        
        recommendations = []
        
        # Health-based recommendations
        health_score = invest_overview.get('overall_health_score', 0)
        
        if health_score < 40:
            recommendations.append(
                "URGENT: Overall INVEST health is critical. Consider dedicated story refinement sessions "
                "to improve quality before continuing development."
            )
        elif health_score < 60:
            recommendations.append(
                "Focus on improving story quality through regular refinement sessions and "
                "INVEST criteria training for the team."
            )
        
        # Problem-specific recommendations
        for problem in problem_areas[:3]:  # Top 3 problems
            if problem['type'] == 'missing_acceptance_criteria':
                if problem['severity'] == 'critical':
                    recommendations.append(
                        "CRITICAL: Add acceptance criteria to all stories before development. "
                        "Consider making this a Definition of Ready requirement."
                    )
                else:
                    recommendations.append(
                        "Improve testability by adding clear acceptance criteria to remaining stories."
                    )
            
            elif problem['type'].startswith('low_') and problem['type'].endswith('_scores'):
                criterion = problem['type'].replace('low_', '').replace('_scores', '')
                recommendations.append(
                    f"Focus on improving {criterion} in story writing. "
                    f"Consider team training on writing {criterion} user stories."
                )
            
            elif problem['type'] == 'low_quality_stories':
                recommendations.append(
                    "High number of low-quality stories detected. Implement story review process "
                    "and consider pair writing for complex stories."
                )
        
        # Coverage recommendations
        if invest_overview.get('criteria_coverage', 0) < 0.8:
            recommendations.append(
                "Improve acceptance criteria coverage to at least 80% for better development predictability."
            )
        
        # INVEST-specific recommendations
        avg_scores = invest_overview.get('avg_invest_scores', {})
        for criterion, score in avg_scores.items():
            if score < 2.5 and len(recommendations) < 8:  # Don't overwhelm with too many
                recommendations.append(
                    f"Improve {criterion} scores through focused story writing workshops and templates."
                )
        
        return recommendations[:8]  # Limit to 8 recommendations