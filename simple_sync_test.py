#!/usr/bin/env python3
"""
Script simplificado para testar a sincronização sem problemas de SQLAlchemy.
"""

import asyncio
import sys
import os

# Add the app directory to the path
sys.path.insert(0, '/app')

async def simple_sync_test():
    """Test sync with simplified approach."""
    try:
        from app.infrastructure.persistence.database import get_db_session
        from app.infrastructure.persistence.repositories import RepositoryFactory
        from app.infrastructure.security.encryption import secret_manager
        from app.infrastructure.ado.client import AdoClient
        from app.infrastructure.ado.service import AdoService
        
        print("🚀 Iniciando teste de sincronização simplificado...")
        
        # Get database session
        async for session in get_db_session():
            repository_factory = RepositoryFactory(session)
            client_repo = repository_factory.client_repository()
            
            # Get client 1
            client = await client_repo.get_by_id(1)
            if not client:
                print("❌ Cliente 1 não encontrado")
                return
            
            print(f"📋 Cliente: {client.name}")
            print(f"📋 Organização: {client.organization}")
            
            # Decrypt PAT
            decrypted_pat = secret_manager.decrypt_pat(client.pat)
            print(f"✅ PAT descriptografado: {decrypted_pat[:10]}...")
            
            # Test ADO connection
            print(f"\n🔍 Testando descoberta de projetos...")
            
            async with AdoClient() as ado_client:
                ado_service = AdoService(ado_client)
                
                try:
                    projects = await ado_service.discover_projects(client.organization, decrypted_pat)
                    print(f"✅ Descobertos {len(projects)} projetos:")
                    
                    for i, project in enumerate(projects[:5], 1):
                        print(f"   {i}. {project.name} (ID: {project.id})")
                    
                    if len(projects) > 5:
                        print(f"   ... e mais {len(projects) - 5} projetos")
                    
                    # Test getting work items from first project
                    if projects:
                        first_project = projects[0]
                        print(f"\n🔍 Testando busca de work items no projeto '{first_project.name}'...")
                        
                        try:
                            work_items = await ado_service.get_work_items_since(
                                client.organization,
                                first_project.id,
                                decrypted_pat,
                                None,  # No since_date - get all
                                10     # Limit to 10 items
                            )
                            
                            print(f"✅ Encontrados {len(work_items)} work items:")
                            for i, item in enumerate(work_items[:3], 1):
                                title = item.fields.get('System.Title', 'Sem título')
                                work_type = item.fields.get('System.WorkItemType', 'Unknown')
                                print(f"   {i}. [{work_type}] {title}")
                            
                            if len(work_items) > 3:
                                print(f"   ... e mais {len(work_items) - 3} work items")
                                
                        except Exception as e:
                            print(f"⚠️  Erro ao buscar work items: {e}")
                    
                except Exception as e:
                    print(f"❌ Erro na descoberta de projetos: {e}")
                    import traceback
                    traceback.print_exc()
            
            break
            
    except Exception as e:
        print(f"❌ Erro: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(simple_sync_test())