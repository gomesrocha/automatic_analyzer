#!/usr/bin/env python3
"""Test analyzing existing stories."""

import asyncio
import logging
from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.application.story_processor import StoryProcessor

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_analyze_stories():
    """Test analyzing existing stories."""
    
    async for session in get_db_session():
        print("🔍 Testando análise de stories existentes...")
        
        try:
            repository_factory = RepositoryFactory(session)
            story_repo = repository_factory.story_repository()
            
            # Get first project
            project_repo = repository_factory.project_repository()
            projects = await project_repo.get_by_client(1)
            
            if not projects:
                print("❌ Nenhum projeto encontrado")
                return
            
            project = projects[0]
            print(f"📋 Projeto: {project.name}")
            
            # Get stories without analysis
            stories = await story_repo.get_by_project(project.id)
            print(f"📚 Stories encontradas: {len(stories)}")
            
            if not stories:
                print("❌ Nenhuma story encontrada")
                return
            
            # Test analyzing first 3 stories
            story_processor = StoryProcessor(repository_factory)
            
            for i, story in enumerate(stories[:3], 1):
                print(f"\n🔍 Analisando story {i}: {story.title[:50]}...")
                
                try:
                    # Force analysis
                    await story_processor._trigger_analysis(story, force_reanalysis=True)
                    print(f"✅ Análise concluída para story {story.id}")
                    
                    # Check if analysis was created
                    analysis_repo = repository_factory.analysis_repository()
                    latest_analysis = await analysis_repo.get_latest_by_story(story.id)
                    
                    if latest_analysis:
                        print(f"   📊 Score: {latest_analysis.overall_score}/5")
                        print(f"   📊 Versão: {latest_analysis.version}")
                    else:
                        print("   ⚠️ Nenhuma análise encontrada após processamento")
                        
                except Exception as e:
                    print(f"❌ Erro ao analisar story {story.id}: {e}")
                    import traceback
                    traceback.print_exc()
            
            # Commit changes
            await session.commit()
            print("\n✅ Transação commitada")
                
        except Exception as e:
            print(f"❌ Erro geral: {e}")
            import traceback
            traceback.print_exc()
            await session.rollback()
        
        break

if __name__ == "__main__":
    asyncio.run(test_analyze_stories())