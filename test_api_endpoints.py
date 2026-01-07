#!/usr/bin/env python3
"""Test API endpoints directly without HTTP server."""

import asyncio
import logging
from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.api.queries import list_projects, list_features, list_stories

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_api_endpoints():
    """Test API endpoints directly."""
    
    async for session in get_db_session():
        print("🔍 Testando endpoints da API diretamente...")
        
        try:
            # Test projects endpoint
            print("\n📋 Testando endpoint de projetos...")
            projects = await list_projects(client_id="1", session=session)
            print(f"✅ Projetos encontrados: {len(projects)}")
            
            if projects:
                project = projects[0]
                print(f"   - Primeiro projeto: {project.name} (ID: {project.id})")
                
                # Test features endpoint
                print(f"\n🏗️ Testando endpoint de features para projeto {project.id}...")
                features = await list_features(project_id=project.id, session=session)
                print(f"✅ Features encontradas: {len(features)}")
                
                if features:
                    for i, feature in enumerate(features[:3], 1):
                        print(f"   {i}. {feature.title[:50]} (ADO ID: {feature.ado_id})")
                
                # Test stories endpoint
                print(f"\n📚 Testando endpoint de stories para projeto {project.id}...")
                stories = await list_stories(project_id=project.id, session=session)
                print(f"✅ Stories encontradas: {len(stories)}")
                
                if stories:
                    for i, story in enumerate(stories[:5], 1):
                        analysis_score = getattr(story, 'analysis_overall', None)
                        print(f"   {i}. {story.title[:50]} (Score: {analysis_score})")
                else:
                    print("   ⚠️ Nenhuma story encontrada")
            else:
                print("   ⚠️ Nenhum projeto encontrado")
                
        except Exception as e:
            print(f"❌ Erro ao testar endpoints: {e}")
            import traceback
            traceback.print_exc()
        
        break

if __name__ == "__main__":
    asyncio.run(test_api_endpoints())