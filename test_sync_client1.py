#!/usr/bin/env python3
"""
Script para testar a sincronização do cliente 1 com o novo PAT.
"""

import asyncio
import sys
import os
import base64

# Add the app directory to the path
sys.path.insert(0, '/app')

async def test_sync_client1():
    """Test sync for client 1."""
    try:
        from app.infrastructure.persistence.database import get_db_session
        from app.infrastructure.persistence.repositories import RepositoryFactory
        from app.infrastructure.security.encryption import secret_manager
        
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
            
            # Decrypt PAT to test
            try:
                decrypted_pat = secret_manager.decrypt_pat(client.pat)
                print(f"✅ PAT descriptografado: {decrypted_pat[:10]}...")
                
                # Test connectivity first
                success = await test_connectivity(client.organization, decrypted_pat)
                
                if success:
                    print("\n🚀 Iniciando sincronização...")
                    
                    # Try sync
                    from app.application.sync_orchestrator import SyncOrchestrator
                    sync_orchestrator = SyncOrchestrator(repository_factory)
                    
                    stats = await sync_orchestrator.sync_client(1)
                    
                    print("✅ Sincronização concluída!")
                    print(f"📊 Projetos descobertos: {stats.projects_discovered}")
                    print(f"📊 Stories processadas: {stats.stories_processed}")
                    print(f"📊 Stories criadas: {stats.stories_created}")
                    print(f"📊 Stories atualizadas: {stats.stories_updated}")
                    print(f"📊 Análises disparadas: {stats.analyses_triggered}")
                    print(f"📊 Erros: {stats.errors_count}")
                    print(f"📊 Duração: {stats.duration_seconds:.2f} segundos")
                    print(f"📊 Taxa de sucesso: {stats.success_rate:.2%}")
                else:
                    print("❌ Falha na conectividade. Não é possível sincronizar.")
                
            except Exception as e:
                print(f"❌ Erro ao descriptografar PAT: {e}")
            
            break
            
    except Exception as e:
        print(f"❌ Erro: {e}")
        import traceback
        traceback.print_exc()

async def test_connectivity(organization, pat):
    """Test Azure DevOps connectivity."""
    print(f"\n🔍 Testando conectividade...")
    
    # Encode PAT for Basic auth
    pat_encoded = base64.b64encode(f":{pat}".encode()).decode()
    
    url = f"https://dev.azure.com/{organization}/_apis/projects?api-version=7.0"
    print(f"🔗 URL: {url}")
    
    import subprocess
    try:
        result = subprocess.run([
            'curl', '-s', '-w', '\\nHTTP_CODE:%{http_code}\\n',
            '-H', f'Authorization: Basic {pat_encoded}',
            '-H', 'Content-Type: application/json',
            '--connect-timeout', '30',
            '--max-time', '60',
            url
        ], capture_output=True, text=True, timeout=70)
        
        if result.stdout:
            lines = result.stdout.strip().split('\\n')
            http_code = None
            response_body = ""
            
            for line in lines:
                if line.startswith('HTTP_CODE:'):
                    http_code = line.split(':')[1]
                else:
                    response_body += line + "\\n"
            
            print(f"📊 Status HTTP: {http_code}")
            
            if http_code == '200':
                print("✅ Conectividade OK!")
                
                # Try to parse JSON response
                try:
                    import json
                    data = json.loads(response_body)
                    if 'value' in data:
                        projects = data['value']
                        print(f"📁 Encontrados {len(projects)} projetos:")
                        for project in projects[:3]:  # Show first 3
                            print(f"   - {project.get('name', 'Unknown')} (ID: {project.get('id', 'Unknown')})")
                        if len(projects) > 3:
                            print(f"   ... e mais {len(projects) - 3} projetos")
                    return True
                except json.JSONDecodeError:
                    print("⚠️  Resposta não é JSON válido")
                    print(f"📄 Resposta: {response_body[:200]}...")
                    return False
                    
            elif http_code == '401':
                print("❌ Erro de autenticação - PAT inválido ou sem permissões")
            elif http_code == '404':
                print("❌ Organização não encontrada")
            elif http_code == '403':
                print("❌ Acesso negado - verifique as permissões do PAT")
            else:
                print(f"❌ Status inesperado: {http_code}")
                print(f"📄 Resposta: {response_body[:300]}...")
        
        return False
        
    except Exception as e:
        print(f"❌ Erro no teste: {e}")
        return False

if __name__ == "__main__":
    asyncio.run(test_sync_client1())