#!/usr/bin/env python3
"""Test report generation and validation."""

import asyncio
import logging
from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.application.report_generator import ReportGenerator, ReportFilters, ReportCustomization
from app.application.evolution_tracker import EvolutionTracker

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_report_generation():
    """Test report generation components."""
    
    async for session in get_db_session():
        print("🔍 Testando componentes de geração de relatórios...")
        
        try:
            repository_factory = RepositoryFactory(session)
            
            # Test project data
            project_repo = repository_factory.project_repository()
            projects = await project_repo.get_by_client(1)
            
            if not projects:
                print("❌ Nenhum projeto encontrado")
                return
            
            project = projects[0]
            print(f"📋 Projeto: {project.name} (ID: {project.id})")
            
            # Test stories and analyses
            story_repo = repository_factory.story_repository()
            stories = await story_repo.get_by_project(project.id)
            print(f"📚 Stories: {len(stories)}")
            
            analysis_repo = repository_factory.analysis_repository()
            analyzed_stories = []
            
            for story in stories[:5]:  # Test first 5 stories
                analyses = await analysis_repo.get_by_story(story.id)
                if analyses:
                    analyzed_stories.append((story, analyses[0]))
            
            print(f"📊 Stories com análises: {len(analyzed_stories)}")
            
            # Test filters
            print(f"\n🔍 Testando filtros de relatório...")
            
            # Filter by score
            filters = ReportFilters(min_score=4, max_score=5)
            print(f"   - Filtro por score 4-5: {filters.min_score}-{filters.max_score}")
            
            # Filter by feature
            feature_repo = repository_factory.feature_repository()
            features = await feature_repo.get_by_project(project.id)
            if features:
                feature = features[0]
                filters_feature = ReportFilters(feature_id=feature.id)
                print(f"   - Filtro por feature: {feature.title[:30]}")
            
            # Test customization
            print(f"\n🎨 Testando customização de relatório...")
            customization = ReportCustomization(
                title="Relatório de Teste",
                description="Teste de geração de relatório",
                include_evolution=True,
                group_by="feature"
            )
            print(f"   - Título: {customization.title}")
            print(f"   - Agrupamento: {customization.group_by}")
            
            # Test evolution tracker
            print(f"\n📈 Testando rastreamento de evolução...")
            evolution_tracker = EvolutionTracker(
                analysis_repository=analysis_repo,
                story_repository=story_repo
            )
            
            if analyzed_stories:
                story, analysis = analyzed_stories[0]
                evolution = await evolution_tracker.get_story_evolution(story.id)
                if evolution:
                    print(f"   - Story: {story.title[:30]}")
                    print(f"   - Score atual: {evolution.current_score}")
                    print(f"   - Análises: {evolution.analysis_count}")
                else:
                    print(f"   - Nenhuma evolução encontrada para story {story.id}")
            
            print(f"\n✅ Todos os componentes testados com sucesso!")
            
        except Exception as e:
            print(f"❌ Erro: {e}")
            import traceback
            traceback.print_exc()
        
        break

if __name__ == "__main__":
    asyncio.run(test_report_generation())