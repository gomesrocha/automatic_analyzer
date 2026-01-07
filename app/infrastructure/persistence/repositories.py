"""Repository pattern implementation for data access."""

import logging
from datetime import datetime
from typing import Generic, List, Optional, Type, TypeVar
# from uuid import int  # Not needed anymore, using int IDs

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
# Using SQLAlchemy directly now

from app.domain.entities import Analysis, Client, Epic, Feature, Project, Report, Story, NonFunctionalRequirement, TestCase
from app.domain.sync_entities import SyncHistory

logger = logging.getLogger(__name__)

T = TypeVar("T")


class BaseRepository(Generic[T]):
    """Base repository with common CRUD operations."""
    
    def __init__(self, session: AsyncSession, model: Type[T]):
        self.session = session
        self.model = model
    
    async def create(self, entity: T) -> T:
        """Create a new entity."""
        self.session.add(entity)
        await self.session.commit()
        await self.session.refresh(entity)
        logger.debug(f"Created {self.model.__name__} with id {entity.id}")
        return entity
    
    async def get_by_id(self, entity_id: int) -> Optional[T]:
        """Get entity by ID."""
        result = await self.session.get(self.model, entity_id)
        return result
    
    async def update(self, entity: T) -> T:
        """Update an existing entity."""
        self.session.add(entity)
        await self.session.commit()
        await self.session.refresh(entity)
        logger.debug(f"Updated {self.model.__name__} with id {entity.id}")
        return entity
    
    async def delete(self, entity_id: int) -> bool:
        """Delete entity by ID."""
        entity = await self.get_by_id(entity_id)
        if entity:
            await self.session.delete(entity)
            await self.session.commit()
            logger.debug(f"Deleted {self.model.__name__} with id {entity_id}")
            return True
        return False
    
    async def list_all(self, limit: int = 1000, offset: int = 0) -> List[T]:
        """List all entities with pagination."""
        statement = select(self.model).limit(limit).offset(offset)
        result = await self.session.execute(statement)
        return list(result.scalars().all())


class ClientRepository(BaseRepository[Client]):
    """Repository for Client entities."""
    
    def __init__(self, session: AsyncSession):
        super().__init__(session, Client)
    
    async def get_by_name(self, name: str) -> Optional[Client]:
        """Get client by name."""
        statement = select(Client).where(Client.name == name)
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()
    
    async def get_by_organization(self, organization: str) -> Optional[Client]:
        """Get client by organization name."""
        statement = select(Client).where(Client.organization == organization)
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()
    
    async def get_active_clients(self) -> List[Client]:
        """Get all active clients."""
        statement = select(Client).where(Client.is_active == True)
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def update_last_sync(self, client_id: int, sync_time: datetime) -> None:
        """Update last sync timestamp for a client."""
        client = await self.get_by_id(client_id)
        if client:
            client.last_sync_at = sync_time
            await self.update(client)


class ProjectRepository(BaseRepository[Project]):
    """Repository for Project entities."""
    
    def __init__(self, session: AsyncSession):
        super().__init__(session, Project)
    
    async def get_by_client_and_ado_id(self, client_id: int, ado_id: str) -> Optional[Project]:
        """Get project by client ID and ADO ID."""
        statement = select(Project).where(
            Project.client_id == client_id,
            Project.ado_id == ado_id
        )
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()
    
    async def get_by_client(self, client_id: int) -> List[Project]:
        """Get all projects for a client."""
        statement = select(Project).where(Project.client_id == client_id)
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def upsert(self, client_id: int, ado_id: str, name: str) -> Project:
        """Insert or update project."""
        existing = await self.get_by_client_and_ado_id(client_id, ado_id)
        
        if existing:
            existing.name = name
            return await self.update(existing)
        else:
            new_project = Project(
                client_id=client_id,
                ado_id=ado_id,
                name=name
            )
            return await self.create(new_project)


class FeatureRepository(BaseRepository[Feature]):
    """Repository for Feature entities."""
    
    def __init__(self, session: AsyncSession):
        super().__init__(session, Feature)
    
    async def get_by_project_and_ado_id(self, project_id: int, ado_id: str) -> Optional[Feature]:
        """Get feature by project ID and ADO ID."""
        statement = select(Feature).where(
            Feature.project_id == project_id,
            Feature.ado_id == ado_id
        )
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()
    
    async def get_by_project(self, project_id: int) -> List[Feature]:
        """Get all features for a project."""
        statement = select(Feature).where(Feature.project_id == project_id)
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def upsert(
        self,
        project_id: int,
        ado_id: str,
        title: str,
        state: Optional[str] = None,
        url: Optional[str] = None
    ) -> Feature:
        """Insert or update feature."""
        existing = await self.get_by_project_and_ado_id(project_id, ado_id)
        
        if existing:
            existing.title = title
            existing.state = state
            existing.url = url
            existing.updated_at = datetime.utcnow()
            return await self.update(existing)
        else:
            new_feature = Feature(
                project_id=project_id,
                ado_id=ado_id,
                title=title,
                state=state,
                url=url
            )
            return await self.create(new_feature)


class EpicRepository(BaseRepository[Epic]):
    """Repository for Epic entities - DEPRECATED: Use FeatureRepository instead."""
    
    def __init__(self, session: AsyncSession):
        super().__init__(session, Epic)
    
    async def get_by_project_and_ado_id(self, project_id: int, ado_id: str) -> Optional[Epic]:
        """Get epic by project ID and ADO ID."""
        statement = select(Epic).where(
            Epic.project_id == project_id,
            Epic.ado_id == ado_id
        )
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()
    
    async def get_by_project(self, project_id: int) -> List[Epic]:
        """Get all epics for a project."""
        statement = select(Epic).where(Epic.project_id == project_id)
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def upsert(
        self,
        project_id: int,
        ado_id: str,
        title: str,
        state: Optional[str] = None,
        url: Optional[str] = None
    ) -> Epic:
        """Insert or update epic."""
        existing = await self.get_by_project_and_ado_id(project_id, ado_id)
        
        if existing:
            existing.title = title
            existing.state = state
            existing.url = url
            return await self.update(existing)
        else:
            new_epic = Epic(
                project_id=project_id,
                ado_id=ado_id,
                title=title,
                state=state,
                url=url
            )
            return await self.create(new_epic)


class StoryRepository(BaseRepository[Story]):
    """Repository for Story entities."""
    
    def __init__(self, session: AsyncSession):
        super().__init__(session, Story)
    
    async def get_by_project_and_ado_id(self, project_id: int, ado_id: str) -> Optional[Story]:
        """Get story by project ID and ADO ID."""
        statement = select(Story).where(
            Story.project_id == project_id,
            Story.ado_id == ado_id
        )
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()
    
    async def get_by_project(self, project_id: int) -> List[Story]:
        """Get all stories for a project."""
        statement = select(Story).where(Story.project_id == project_id)
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def get_by_feature(self, feature_id: int) -> List[Story]:
        """Get all stories for a feature."""
        statement = select(Story).where(Story.feature_id == feature_id)
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def get_by_epic(self, epic_id: int) -> List[Story]:
        """Get all stories for an epic - DEPRECATED: Use get_by_feature instead."""
        statement = select(Story).where(Story.epic_id == epic_id)
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def get_by_client(self, client_id: int) -> List[Story]:
        """Get all stories for a client."""
        statement = (
            select(Story)
            .join(Project)
            .where(Project.client_id == client_id)
        )
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def get_latest_changed_date(self, project_id: int) -> Optional[datetime]:
        """Get the latest changed_date for stories in a project."""
        statement = (
            select(func.max(Story.changed_date))
            .where(Story.project_id == project_id)
        )
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()
    
    async def upsert(
        self,
        project_id: int,
        ado_id: str,
        work_item_type: str,
        title: str,
        changed_date: datetime,
        rev: int,
        feature_id: Optional[int] = None,
        epic_id: Optional[int] = None,  # DEPRECATED: Use feature_id instead
        description: Optional[str] = None,
        acceptance_criteria: Optional[str] = None,
        state: Optional[str] = None,
        url: Optional[str] = None
    ) -> tuple[Story, bool]:
        """Insert or update story. Returns (story, was_created)."""
        existing = await self.get_by_project_and_ado_id(project_id, ado_id)
        
        # Calculate content hash
        content_hash = Story.calculate_content_hash(title, description, acceptance_criteria)
        
        if existing:
            # Update existing story
            existing.feature_id = feature_id
            existing.epic_id = epic_id
            existing.work_item_type = work_item_type
            existing.title = title
            existing.description = description
            existing.acceptance_criteria = acceptance_criteria
            existing.state = state
            existing.changed_date = changed_date
            existing.rev = rev
            existing.url = url
            existing.content_hash = content_hash
            existing.updated_at = datetime.utcnow()
            
            updated_story = await self.update(existing)
            return updated_story, False
        else:
            # Create new story
            new_story = Story(
                project_id=project_id,
                feature_id=feature_id,
                epic_id=epic_id,
                ado_id=ado_id,
                work_item_type=work_item_type,
                title=title,
                description=description,
                acceptance_criteria=acceptance_criteria,
                state=state,
                changed_date=changed_date,
                rev=rev,
                url=url,
                content_hash=content_hash
            )
            created_story = await self.create(new_story)
            return created_story, True
    
    async def count_by_project(self, project_id: int) -> int:
        """Count stories in a project."""
        statement = select(func.count(Story.id)).where(Story.project_id == project_id)
        result = await self.session.execute(statement)
        return result.scalar_one()
    
    async def get_latest_update_time(self, project_id: int) -> Optional[datetime]:
        """Get the latest update time for stories in a project."""
        statement = (
            select(func.max(Story.changed_date))
            .where(Story.project_id == project_id)
        )
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()
    
    async def get_stories_without_acceptance_criteria(
        self, 
        project_id: int, 
        limit: int = 50, 
        offset: int = 0
    ) -> List[Story]:
        """Get stories that are missing acceptance criteria."""
        statement = (
            select(Story)
            .where(
                Story.project_id == project_id,
                (Story.acceptance_criteria.is_(None) | (Story.acceptance_criteria == ""))
            )
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def count_stories_without_acceptance_criteria(self, project_id: int) -> int:
        """Count stories without acceptance criteria in a project."""
        statement = (
            select(func.count(Story.id))
            .where(
                Story.project_id == project_id,
                (Story.acceptance_criteria.is_(None) | (Story.acceptance_criteria == ""))
            )
        )
        result = await self.session.execute(statement)
        return result.scalar_one()


class AnalysisRepository(BaseRepository[Analysis]):
    """Repository for Analysis entities."""
    
    def __init__(self, session: AsyncSession):
        super().__init__(session, Analysis)
    
    async def get_by_story(self, story_id: int) -> List[Analysis]:
        """Get all analyses for a story, ordered by creation date desc."""
        statement = (
            select(Analysis)
            .where(Analysis.story_id == story_id)
            .order_by(desc(Analysis.created_at))
        )
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def get_latest_by_story(self, story_id: int) -> Optional[Analysis]:
        """Get the most recent analysis for a story."""
        statement = (
            select(Analysis)
            .where(Analysis.story_id == story_id)
            .order_by(desc(Analysis.created_at))
            .limit(1)
        )
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()
    
    async def create_analysis(
        self,
        story_id: int,
        model_name: str,
        input_hash: str,
        overall_score: Optional[int] = None,
        smart_json: Optional[dict] = None,
        feasibility: Optional[dict] = None,
        testability: Optional[dict] = None,
        analysis_text: Optional[str] = None,
        # Evolution tracking fields
        version: int = 1,
        previous_score: Optional[int] = None,
        score_delta: Optional[int] = None,
        change_reason: Optional[str] = None,
        model_version: Optional[str] = None,
        processing_time_ms: Optional[int] = None,
        # INVEST fields
        independent_score: Optional[int] = None,
        negotiable_score: Optional[int] = None,
        valuable_score: Optional[int] = None,
        estimable_score: Optional[int] = None,
        small_score: Optional[int] = None,
        testable_score: Optional[int] = None,
        has_acceptance_criteria: bool = True,
        penalty_reason: Optional[str] = None,
        invest_analysis_text: Optional[str] = None
    ) -> Analysis:
        """Create a new analysis record with evolution tracking and INVEST fields."""
        analysis = Analysis(
            story_id=story_id,
            model_name=model_name,
            input_hash=input_hash,
            overall_score=overall_score,
            smart_json=smart_json,
            feasibility=feasibility,
            testability=testability,
            analysis_text=analysis_text,
            version=version,
            previous_score=previous_score,
            score_delta=score_delta,
            change_reason=change_reason,
            model_version=model_version,
            processing_time_ms=processing_time_ms,
            # INVEST fields
            independent_score=independent_score,
            negotiable_score=negotiable_score,
            valuable_score=valuable_score,
            estimable_score=estimable_score,
            small_score=small_score,
            testable_score=testable_score,
            has_acceptance_criteria=has_acceptance_criteria,
            penalty_reason=penalty_reason,
            invest_analysis_text=invest_analysis_text
        )
        return await self.create(analysis)
    
    async def get_by_story_and_version(
        self,
        story_id: int,
        version: int
    ) -> Optional[Analysis]:
        """Get analysis by story ID and version number."""
        statement = (
            select(Analysis)
            .where(Analysis.story_id == story_id, Analysis.version == version)
        )
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()
    
    async def get_analyses_in_date_range(
        self,
        story_ids: List[int],
        date_from: datetime,
        date_to: datetime
    ) -> List[Analysis]:
        """Get analyses for multiple stories within a date range."""
        statement = (
            select(Analysis)
            .where(
                Analysis.story_id.in_(story_ids),
                Analysis.created_at >= date_from,
                Analysis.created_at <= date_to
            )
            .order_by(Analysis.created_at.desc())
        )
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def get_analyses_with_score_changes(
        self,
        story_ids: List[int],
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None
    ) -> List[Analysis]:
        """Get analyses that have score changes (not first analyses)."""
        statement = select(Analysis).where(
            Analysis.story_id.in_(story_ids),
            Analysis.score_delta.is_not(None)
        )
        
        if date_from:
            statement = statement.where(Analysis.created_at >= date_from)
        if date_to:
            statement = statement.where(Analysis.created_at <= date_to)
        
        statement = statement.order_by(Analysis.created_at.desc())
        
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def get_improvement_analyses(
        self,
        story_ids: List[int],
        min_improvement: int = 1,
        limit: Optional[int] = None
    ) -> List[Analysis]:
        """Get analyses with score improvements."""
        statement = (
            select(Analysis)
            .where(
                Analysis.story_id.in_(story_ids),
                Analysis.score_delta >= min_improvement
            )
            .order_by(Analysis.score_delta.desc())
        )
        
        if limit:
            statement = statement.limit(limit)
        
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def get_regression_analyses(
        self,
        story_ids: List[int],
        max_regression: int = -1,
        limit: Optional[int] = None
    ) -> List[Analysis]:
        """Get analyses with score regressions."""
        statement = (
            select(Analysis)
            .where(
                Analysis.story_id.in_(story_ids),
                Analysis.score_delta <= max_regression
            )
            .order_by(Analysis.score_delta.asc())
        )
        
        if limit:
            statement = statement.limit(limit)
        
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def get_analysis_statistics(
        self,
        story_ids: List[int],
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None
    ) -> dict:
        """Get statistical information about analyses."""
        # Get analyses with score changes
        analyses = await self.get_analyses_with_score_changes(
            story_ids, date_from, date_to
        )
        
        if not analyses:
            return {
                "total_analyses": 0,
                "improvements": 0,
                "regressions": 0,
                "stable": 0,
                "avg_score_change": 0.0,
                "max_improvement": 0,
                "max_regression": 0
            }
        
        improvements = [a for a in analyses if a.score_delta > 0]
        regressions = [a for a in analyses if a.score_delta < 0]
        stable = [a for a in analyses if a.score_delta == 0]
        
        score_changes = [a.score_delta for a in analyses if a.score_delta is not None]
        avg_change = sum(score_changes) / len(score_changes) if score_changes else 0.0
        
        return {
            "total_analyses": len(analyses),
            "improvements": len(improvements),
            "regressions": len(regressions),
            "stable": len(stable),
            "avg_score_change": avg_change,
            "max_improvement": max(score_changes) if score_changes else 0,
            "max_regression": min(score_changes) if score_changes else 0
        }
    
    async def count_analyzed_by_project(self, project_id: int) -> int:
        """Count analyzed stories in a project."""
        statement = (
            select(func.count(func.distinct(Analysis.story_id)))
            .join(Story)
            .where(Story.project_id == project_id)
        )
        result = await self.session.execute(statement)
        return result.scalar_one()
    
    async def count_by_project_since(self, project_id: int, since_date: datetime) -> int:
        """Count analyses for a project since a specific date."""
        statement = (
            select(func.count(Analysis.id))
            .join(Story)
            .where(
                Story.project_id == project_id,
                Analysis.created_at >= since_date
            )
        )
        result = await self.session.execute(statement)
        return result.scalar_one()
    
    async def get_avg_score_by_project(self, project_id: int) -> Optional[float]:
        """Get average quality score for a project."""
        statement = (
            select(func.avg(Analysis.overall_score))
            .join(Story)
            .where(Story.project_id == project_id)
        )
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()
    
    async def get_invest_metrics_by_project(
        self, 
        project_id: int, 
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None
    ) -> Optional[dict]:
        """Get INVEST metrics for a project."""
        try:
            # Base query for analyses in the project
            query = (
                select(Analysis)
                .join(Story)
                .where(Story.project_id == project_id)
            )
            
            # Add date filters if provided
            if date_from:
                query = query.where(Analysis.created_at >= date_from)
            if date_to:
                query = query.where(Analysis.created_at <= date_to)
            
            # Get latest analysis per story
            subquery = (
                select(
                    Analysis.story_id,
                    func.max(Analysis.created_at).label('max_created_at')
                )
                .join(Story)
                .where(Story.project_id == project_id)
                .group_by(Analysis.story_id)
            ).subquery()
            
            latest_analyses_query = (
                select(Analysis)
                .join(
                    subquery,
                    (Analysis.story_id == subquery.c.story_id) &
                    (Analysis.created_at == subquery.c.max_created_at)
                )
            )
            
            result = await self.session.execute(latest_analyses_query)
            analyses = list(result.scalars().all())
            
            if not analyses:
                return None
            
            # Calculate INVEST metrics
            invest_analyses = [a for a in analyses if a.invest_total_score is not None]
            stories_without_criteria = len([a for a in analyses if not a.has_acceptance_criteria])
            
            if not invest_analyses:
                return {
                    "avg_invest_score": None,
                    "invest_coverage_percentage": 0.0,
                    "stories_without_criteria": stories_without_criteria,
                    "avg_independent_score": None,
                    "avg_negotiable_score": None,
                    "avg_valuable_score": None,
                    "avg_estimable_score": None,
                    "avg_small_score": None,
                    "avg_testable_score": None,
                    "recommendations": []
                }
            
            # Calculate averages
            avg_invest_score = sum(a.invest_total_score for a in invest_analyses) / len(invest_analyses)
            avg_independent = sum(a.independent_score or 0 for a in invest_analyses) / len(invest_analyses)
            avg_negotiable = sum(a.negotiable_score or 0 for a in invest_analyses) / len(invest_analyses)
            avg_valuable = sum(a.valuable_score or 0 for a in invest_analyses) / len(invest_analyses)
            avg_estimable = sum(a.estimable_score or 0 for a in invest_analyses) / len(invest_analyses)
            avg_small = sum(a.small_score or 0 for a in invest_analyses) / len(invest_analyses)
            avg_testable = sum(a.testable_score or 0 for a in invest_analyses) / len(invest_analyses)
            
            # Generate recommendations
            recommendations = []
            if stories_without_criteria > 0:
                recommendations.append(f"Add acceptance criteria to {stories_without_criteria} stories to improve INVEST scores")
            if avg_testable < 3.0:
                recommendations.append("Focus on improving testability by adding clearer acceptance criteria")
            if avg_valuable < 3.0:
                recommendations.append("Review story value propositions to ensure business value is clear")
            if avg_independent < 3.0:
                recommendations.append("Review story dependencies to improve independence")
            
            return {
                "avg_invest_score": avg_invest_score,
                "invest_coverage_percentage": (len(invest_analyses) / len(analyses)) * 100,
                "stories_without_criteria": stories_without_criteria,
                "avg_independent_score": avg_independent,
                "avg_negotiable_score": avg_negotiable,
                "avg_valuable_score": avg_valuable,
                "avg_estimable_score": avg_estimable,
                "avg_small_score": avg_small,
                "avg_testable_score": avg_testable,
                "recommendations": recommendations
            }
            
        except Exception as e:
            logger.error(f"Error getting INVEST metrics for project {project_id}: {e}")
            return None
    
    async def get_invest_summary_by_project(self, project_id: int) -> Optional[dict]:
        """Get INVEST summary for a project."""
        try:
            # Get basic metrics
            invest_metrics = await self.get_invest_metrics_by_project(project_id)
            if not invest_metrics:
                return None
            
            # Get quality score average
            avg_quality_score = await self.get_avg_score_by_project(project_id)
            
            return {
                "avg_quality_score": avg_quality_score,
                "avg_invest_score": invest_metrics["avg_invest_score"],
                "stories_without_criteria": invest_metrics["stories_without_criteria"]
            }
            
        except Exception as e:
            logger.error(f"Error getting INVEST summary for project {project_id}: {e}")
            return None
    
    async def count_total_analyses(self) -> int:
        """Count total number of analyses in the system."""
        statement = select(func.count(Analysis.id))
        result = await self.session.execute(statement)
        return result.scalar_one()
    
    async def count_invest_analyses(self) -> int:
        """Count analyses that have INVEST scores."""
        statement = select(func.count(Analysis.id)).where(Analysis.invest_total_score.isnot(None))
        result = await self.session.execute(statement)
        return result.scalar_one()
    
    async def count_analyses_since(self, since_date: datetime) -> int:
        """Count analyses created since a specific date."""
        statement = select(func.count(Analysis.id)).where(Analysis.created_at >= since_date)
        result = await self.session.execute(statement)
        return result.scalar_one()
    
    async def count_invest_analyses_since(self, since_date: datetime) -> int:
        """Count INVEST analyses created since a specific date."""
        statement = (
            select(func.count(Analysis.id))
            .where(
                Analysis.created_at >= since_date,
                Analysis.invest_total_score.isnot(None)
            )
        )
        result = await self.session.execute(statement)
        return result.scalar_one()
    
    async def get_invest_trends(
        self,
        project_id: int,
        start_date: datetime,
        end_date: datetime,
        criterion: Optional[str] = None
    ) -> dict:
        """Get INVEST score trends over time for a project."""
        try:
            # This is a simplified implementation
            # In a full implementation, you might want to group by time periods
            
            query = (
                select(Analysis)
                .join(Story)
                .where(
                    Story.project_id == project_id,
                    Analysis.created_at >= start_date,
                    Analysis.created_at <= end_date,
                    Analysis.invest_total_score.isnot(None)
                )
                .order_by(Analysis.created_at)
            )
            
            result = await self.session.execute(query)
            analyses = list(result.scalars().all())
            
            if not analyses:
                return {"trends": [], "summary": {}}
            
            # Calculate trend data
            trends = []
            for analysis in analyses:
                trend_point = {
                    "date": analysis.created_at.isoformat(),
                    "invest_total_score": analysis.invest_total_score,
                    "independent_score": analysis.independent_score,
                    "negotiable_score": analysis.negotiable_score,
                    "valuable_score": analysis.valuable_score,
                    "estimable_score": analysis.estimable_score,
                    "small_score": analysis.small_score,
                    "testable_score": analysis.testable_score
                }
                
                if criterion and hasattr(analysis, f"{criterion}_score"):
                    trend_point["criterion_score"] = getattr(analysis, f"{criterion}_score")
                
                trends.append(trend_point)
            
            # Calculate summary
            avg_scores = {
                "avg_invest_total": sum(a.invest_total_score for a in analyses) / len(analyses),
                "avg_independent": sum(a.independent_score or 0 for a in analyses) / len(analyses),
                "avg_negotiable": sum(a.negotiable_score or 0 for a in analyses) / len(analyses),
                "avg_valuable": sum(a.valuable_score or 0 for a in analyses) / len(analyses),
                "avg_estimable": sum(a.estimable_score or 0 for a in analyses) / len(analyses),
                "avg_small": sum(a.small_score or 0 for a in analyses) / len(analyses),
                "avg_testable": sum(a.testable_score or 0 for a in analyses) / len(analyses)
            }
            
            return {
                "trends": trends,
                "summary": avg_scores,
                "total_analyses": len(analyses),
                "period": {
                    "start": start_date.isoformat(),
                    "end": end_date.isoformat()
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting INVEST trends for project {project_id}: {e}")
            return {"trends": [], "summary": {}, "error": str(e)}


class ReportRepository(BaseRepository[Report]):
    """Repository for Report entities."""
    
    def __init__(self, session: AsyncSession):
        super().__init__(session, Report)
    
    async def get_by_project(
        self, 
        project_id: int, 
        limit: Optional[int] = None, 
        offset: Optional[int] = None
    ) -> List[Report]:
        """Get reports for a project with optional pagination."""
        statement = (
            select(Report)
            .where(Report.project_id == project_id)
            .order_by(desc(Report.generated_at))
        )
        
        if offset is not None:
            statement = statement.offset(offset)
        if limit is not None:
            statement = statement.limit(limit)
        
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def count_by_project(self, project_id: int) -> int:
        """Count total reports for a project."""
        statement = (
            select(func.count(Report.id))
            .where(Report.project_id == project_id)
        )
        result = await self.session.execute(statement)
        return result.scalar() or 0
    
    async def get_by_status(self, status: str) -> List[Report]:
        """Get reports by status."""
        statement = (
            select(Report)
            .where(Report.status == status)
            .order_by(Report.generated_at)
        )
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def get_active_reports(self, project_id: Optional[int] = None) -> List[Report]:
        """Get active (non-expired) reports."""
        statement = select(Report).where(
            Report.status == "completed",
            func.coalesce(Report.expires_at, datetime.max) > datetime.utcnow()
        )
        
        if project_id:
            statement = statement.where(Report.project_id == project_id)
        
        statement = statement.order_by(desc(Report.generated_at))
        
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def create_report(
        self,
        project_id: int,
        report_type: str,
        title: str,
        description: Optional[str] = None,
        filters_json: Optional[str] = None,
        total_stories: int = 0,
        analyzed_stories: int = 0,
        avg_score: Optional[float] = None,
        generated_by: Optional[str] = None,
        expires_at: Optional[datetime] = None
    ) -> Report:
        """Create a new report record."""
        report = Report(
            project_id=project_id,
            report_type=report_type,
            title=title,
            description=description,
            filters_json=filters_json,
            total_stories=total_stories,
            analyzed_stories=analyzed_stories,
            avg_score=avg_score,
            generated_by=generated_by,
            expires_at=expires_at,
            status="pending"
        )
        return await self.create(report)
    
    async def update_report_status(
        self,
        report_id: int,
        status: str,
        file_path: Optional[str] = None,
        file_size_bytes: Optional[int] = None,
        error_message: Optional[str] = None
    ) -> Optional[Report]:
        """Update report status and file information."""
        report = await self.get_by_id(report_id)
        if not report:
            return None
        
        report.status = status
        if file_path:
            report.file_path = file_path
        if file_size_bytes:
            report.file_size_bytes = file_size_bytes
        if error_message:
            report.error_message = error_message
        
        return await self.update(report)
    
    async def cleanup_expired_reports(self) -> int:
        """Remove expired reports and return count of deleted reports."""
        expired_reports = await self.session.execute(
            select(Report).where(
                Report.expires_at.is_not(None),
                Report.expires_at < datetime.utcnow()
            )
        )
        
        reports_to_delete = list(expired_reports.scalars().all())
        count = len(reports_to_delete)
        
        for report in reports_to_delete:
            await self.session.delete(report)
        
        await self.session.commit()
        return count


class RepositoryFactory:
    """Factory for creating repository instances."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    def client_repository(self) -> ClientRepository:
        """Create client repository."""
        return ClientRepository(self.session)
    
    def project_repository(self) -> ProjectRepository:
        """Create project repository."""
        return ProjectRepository(self.session)
    
    def feature_repository(self) -> FeatureRepository:
        """Create feature repository."""
        return FeatureRepository(self.session)
    
    def epic_repository(self) -> EpicRepository:
        """Create epic repository - DEPRECATED: Use feature_repository instead."""
        return EpicRepository(self.session)
    
    def story_repository(self) -> StoryRepository:
        """Create story repository."""
        return StoryRepository(self.session)
    
    def analysis_repository(self) -> AnalysisRepository:
        """Create analysis repository."""
        return AnalysisRepository(self.session)
    
    def report_repository(self) -> ReportRepository:
        """Create report repository."""
        return ReportRepository(self.session)
    
    def nfr_repository(self) -> 'NFRRepository':
        """Create non-functional requirements repository."""
        return NFRRepository(self.session)
    
    def test_case_repository(self) -> 'TestCaseRepository':
        """Create test case repository."""
        return TestCaseRepository(self.session)
    
    def sync_history_repository(self) -> 'SyncHistoryRepository':
        """Create sync history repository."""
        from app.infrastructure.persistence.sync_history_repository import SyncHistoryRepository
        return SyncHistoryRepository(self.session)


class NFRRepository(BaseRepository[NonFunctionalRequirement]):
    """Repository for Non-Functional Requirements entities."""
    
    def __init__(self, session: AsyncSession):
        super().__init__(session, NonFunctionalRequirement)
    
    async def get_by_story(self, story_id: int) -> List[NonFunctionalRequirement]:
        """Get all NFRs for a specific story."""
        statement = (
            select(NonFunctionalRequirement)
            .where(NonFunctionalRequirement.story_id == story_id)
            .order_by(NonFunctionalRequirement.category, NonFunctionalRequirement.priority)
        )
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def get_by_story_and_category(
        self, 
        story_id: int, 
        category: str
    ) -> List[NonFunctionalRequirement]:
        """Get NFRs for a specific story and category."""
        statement = (
            select(NonFunctionalRequirement)
            .where(
                NonFunctionalRequirement.story_id == story_id,
                NonFunctionalRequirement.category == category
            )
            .order_by(NonFunctionalRequirement.priority)
        )
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def get_by_categories(
        self, 
        story_id: int, 
        categories: List[str]
    ) -> List[NonFunctionalRequirement]:
        """Get NFRs for a specific story filtered by categories."""
        statement = (
            select(NonFunctionalRequirement)
            .where(
                NonFunctionalRequirement.story_id == story_id,
                NonFunctionalRequirement.category.in_(categories)
            )
            .order_by(NonFunctionalRequirement.category, NonFunctionalRequirement.priority)
        )
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def delete_by_story(self, story_id: int) -> int:
        """Delete all NFRs for a specific story. Returns count of deleted records."""
        statement = select(NonFunctionalRequirement).where(
            NonFunctionalRequirement.story_id == story_id
        )
        result = await self.session.execute(statement)
        nfrs = list(result.scalars().all())
        
        count = len(nfrs)
        for nfr in nfrs:
            await self.session.delete(nfr)
        
        await self.session.commit()
        return count
    
    async def create_nfr(
        self,
        story_id: int,
        category: str,
        requirement: str,
        priority: Optional[str] = None,
        metric: Optional[str] = None,
        model_version: Optional[str] = None,
        confidence_score: Optional[float] = None
    ) -> NonFunctionalRequirement:
        """Create a new NFR record."""
        nfr = NonFunctionalRequirement(
            story_id=story_id,
            category=category,
            requirement=requirement,
            priority=priority,
            metric=metric,
            model_version=model_version,
            confidence_score=confidence_score
        )
        return await self.create(nfr)


class TestCaseRepository(BaseRepository[TestCase]):
    """Repository for Test Case entities."""
    
    def __init__(self, session: AsyncSession):
        super().__init__(session, TestCase)
    
    async def get_by_story(self, story_id: int) -> List[TestCase]:
        """Get all test cases for a specific story."""
        statement = (
            select(TestCase)
            .where(TestCase.story_id == story_id)
            .order_by(TestCase.test_type, TestCase.priority, TestCase.title)
        )
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def get_by_story_and_type(
        self, 
        story_id: int, 
        test_type: str
    ) -> List[TestCase]:
        """Get test cases for a specific story and type."""
        statement = (
            select(TestCase)
            .where(
                TestCase.story_id == story_id,
                TestCase.test_type == test_type
            )
            .order_by(TestCase.priority, TestCase.title)
        )
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def get_by_types(
        self, 
        story_id: int, 
        test_types: List[str]
    ) -> List[TestCase]:
        """Get test cases for a specific story filtered by types."""
        statement = (
            select(TestCase)
            .where(
                TestCase.story_id == story_id,
                TestCase.test_type.in_(test_types)
            )
            .order_by(TestCase.test_type, TestCase.priority, TestCase.title)
        )
        result = await self.session.execute(statement)
        return list(result.scalars().all())
    
    async def delete_by_story(self, story_id: int) -> int:
        """Delete all test cases for a specific story. Returns count of deleted records."""
        statement = select(TestCase).where(TestCase.story_id == story_id)
        result = await self.session.execute(statement)
        test_cases = list(result.scalars().all())
        
        count = len(test_cases)
        for test_case in test_cases:
            await self.session.delete(test_case)
        
        await self.session.commit()
        return count
    
    async def create_test_case(
        self,
        story_id: int,
        title: str,
        steps: str,  # JSON string
        expected_result: str,
        test_type: str,
        description: Optional[str] = None,
        preconditions: Optional[str] = None,
        priority: Optional[str] = None,
        model_version: Optional[str] = None
    ) -> TestCase:
        """Create a new test case record."""
        test_case = TestCase(
            story_id=story_id,
            title=title,
            description=description,
            preconditions=preconditions,
            steps=steps,
            expected_result=expected_result,
            test_type=test_type,
            priority=priority,
            model_version=model_version
        )
        return await self.create(test_case)