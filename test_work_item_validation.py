#!/usr/bin/env python3
"""Test work item validation to see why stories are not being processed."""

import asyncio
import logging
from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.infrastructure.security.encryption import secret_manager
from app.infrastructure.ado.client import AdoClient
from app.infrastructure.ado.service import AdoService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_work_item_validation():
    """Test work item validation and processing."""
    
    async for session in get_db_session():
        repository_factory = RepositoryFactory(session)
        client_repo = repository_factory.client_repository()
        
        # Get client 1
        client = await client_repo.get_by_id(1)
        if not client:
            print("❌ Cliente 1 não encontrado")
            return
        
        print(f"📋 Cliente: {client.name}")
        
        # Decrypt PAT
        decrypted_pat = secret_manager.decrypt_pat(client.pat)
        
        # Get first project
        project_repo = repository_factory.project_repository()
        projects = await project_repo.get_by_client(client.id)
        
        if not projects:
            print("❌ Nenhum projeto encontrado")
            return
        
        project = projects[0]
        print(f"📋 Projeto: {project.name} (ADO ID: {project.ado_id})")
        
        # Test ADO connection and work item validation
        async with AdoClient() as ado_client:
            ado_service = AdoService(ado_client)
            
            # Get work items
            work_items = await ado_service.get_work_items_since(
                client.organization,
                project.ado_id,
                decrypted_pat,
                None,  # No since_date
                10     # Limit to 10 items
            )
            
            print(f"✅ Encontrados {len(work_items)} work items")
            
            # Test validation for each work item
            valid_count = 0
            invalid_count = 0
            
            for i, work_item in enumerate(work_items[:5], 1):
                title = work_item.fields.get('System.Title', 'Sem título')
                work_type = work_item.fields.get('System.WorkItemType', 'Unknown')
                state = work_item.fields.get('System.State', 'Unknown')
                
                # Test validation
                is_valid = ado_service.validate_work_item_for_sync(work_item)
                
                if is_valid:
                    valid_count += 1
                    print(f"   ✅ {i}. [{work_type}] {title[:50]} (State: {state})")
                    
                    # Test data extraction
                    try:
                        work_item_data = ado_service.extract_work_item_data(work_item)
                        print(f"      📊 Dados extraídos: {list(work_item_data.keys())}")
                        
                        # Show some key data
                        print(f"      🔑 ADO ID: {work_item_data.get('ado_id')}")
                        print(f"      🔑 Changed Date: {work_item_data.get('changed_date')}")
                        print(f"      🔑 Rev: {work_item_data.get('rev')}")
                        
                    except Exception as e:
                        print(f"      ❌ Erro na extração de dados: {e}")
                        
                else:
                    invalid_count += 1
                    print(f"   ❌ {i}. [{work_type}] {title[:50]} (State: {state}) - INVÁLIDO")
            
            print(f"\n📊 Resumo da validação:")
            print(f"   ✅ Válidos: {valid_count}")
            print(f"   ❌ Inválidos: {invalid_count}")
            
            # Test story repository operations
            print(f"\n🔍 Testando operações do repositório de stories...")
            story_repo = repository_factory.story_repository()
            
            # Check existing stories
            existing_stories = await story_repo.get_by_project(project.id)
            print(f"   📚 Stories existentes no projeto: {len(existing_stories)}")
            
            if existing_stories:
                for story in existing_stories[:3]:
                    print(f"      - {story.title[:50]} (ADO ID: {story.ado_id})")
            
            # Test feature repository
            print(f"\n🔍 Testando operações do repositório de features...")
            feature_repo = repository_factory.feature_repository()
            
            existing_features = await feature_repo.get_by_project(project.id)
            print(f"   🏗️ Features existentes no projeto: {len(existing_features)}")
            
            if existing_features:
                for feature in existing_features[:3]:
                    print(f"      - {feature.title[:50]} (ADO ID: {feature.ado_id})")
        
        break

if __name__ == "__main__":
    asyncio.run(test_work_item_validation())