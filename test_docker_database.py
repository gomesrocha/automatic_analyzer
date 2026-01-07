#!/usr/bin/env python3
"""Test the Docker database to see if it has data."""

import asyncio
import logging
import os
from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories import RepositoryFactory

# Force use of Docker database path
os.environ["DATABASE_URL"] = "sqlite:///./data/ado_analyzer.db"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_docker_database():
    """Test the Docker database."""
    
    async for session in get_db_session():
        print("🔍 Testando banco de dados do Docker (data/ado_analyzer.db)...")
        
        try:
            repository_factory = RepositoryFactory(session)
            
            # Test clients
            client_repo = repository_factory.client_repository()
            clients = await client_repo.list_all()
            print(f"👥 Clientes: {len(clients)}")
            
            if clients:
                client = clients[0]
                print(f"   - {client.name} (ID: {client.id})")
                
                # Test projects
                project_repo = repository_factory.project_repository()
                projects = await project_repo.get_by_client(client.id)
                print(f"📋 Projetos: {len(projects)}")
                
                if projects:
                    project = projects[0]
                    print(f"   - {project.name} (ID: {project.id})")
                    
                    # Test features
                    feature_repo = repository_factory.feature_repository()
                    features = await feature_repo.get_by_project(project.id)
                    print(f"🏗️ Features: {len(features)}")
                    
                    # Test stories
                    story_repo = repository_factory.story_repository()
                    stories = await story_repo.get_by_project(project.id)
                    print(f"📚 Stories: {len(stories)}")
                    
                    if stories:
                        for i, story in enumerate(stories[:3], 1):
                            print(f"   {i}. {story.title[:50]} (ADO ID: {story.ado_id})")
                    
                    # Test analyses
                    analysis_repo = repository_factory.analysis_repository()
                    if stories:
                        first_story = stories[0]
                        analyses = await analysis_repo.get_by_story(first_story.id)
                        print(f"📊 Análises para primeira story: {len(analyses)}")
                        
                        if analyses:
                            analysis = analyses[0]
                            print(f"   - Score: {analysis.overall_score}/5")
                else:
                    print("   ⚠️ Nenhum projeto encontrado")
            else:
                print("   ⚠️ Nenhum cliente encontrado")
                
        except Exception as e:
            print(f"❌ Erro: {e}")
            import traceback
            traceback.print_exc()
        
        break

if __name__ == "__main__":
    asyncio.run(test_docker_database())