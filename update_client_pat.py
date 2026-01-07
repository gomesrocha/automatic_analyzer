#!/usr/bin/env python3
"""
Script para atualizar o PAT do cliente 1 e testar a conectividade.
"""

import asyncio
import sys
import os
import base64
import getpass

# Add the app directory to the path
sys.path.insert(0, '/app')

async def update_and_test_pat():
    """Update PAT for client 1 and test connectivity."""
    try:
        from app.infrastructure.persistence.database import get_db_session
        from app.infrastructure.persistence.repositories import RepositoryFactory
        from app.infrastructure.security.encryption import secret_manager
        
        # Get new PAT from user input
        print("Por favor, cole o novo Personal Access Token (PAT) do Azure DevOps:")
        new_pat = input("PAT: ").strip()
        
        if not new_pat:
            print("❌ PAT não pode estar vazio")
            return
        
        if len(new_pat) < 20:
            print("❌ PAT parece muito curto. Verifique se copiou corretamente.")
            return
        
        print(f"✅ PAT recebido: {new_pat[:10]}...")
        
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
            
            # Encrypt the new PAT
            try:
                encrypted_pat = secret_manager.encrypt_pat(new_pat)
                print("✅ PAT criptografado com sucesso")
            except Exception as e:
                print(f"❌ Erro ao criptografar PAT: {e}")
                return
            
            # Update client with new PAT
            client.pat = encrypted_pat
            await client_repo.update(client)
            await session.commit()
            
            print("✅ PAT atualizado no banco de dados")
            
            # Test connectivity
            await test_ado_connectivity(client.organization, new_pat)
            
            break
            
    except Exception as e:
        print(f"❌ Erro: {e}")
        import traceback
        traceback.print_exc()

async def test_ado_connectivity(organization, pat):
    """Test Azure DevOps connectivity."""
    print(f"\n🔍 Testando conectividade com Azure DevOps...")
    print(f"📋 Organização: {organization}")
    
    # Encode PAT for Basic auth
    pat_encoded = base64.b64encode(f":{pat}".encode()).decode()
    
    # Test different URLs
    test_urls = [
        f"https://dev.azure.com/{organization}/_apis/projects?api-version=7.0",
        f"https://{organization}.visualstudio.com/_apis/projects?api-version=7.0"
    ]
    
    for i, url in enumerate(test_urls, 1):
        print(f"\n🔗 Teste {i}: {url}")
        
        import subprocess
        try:
            result = subprocess.run([
                'curl', '-s', '-w', '\\nHTTP_CODE:%{http_code}\\n',
                '-H', f'Authorization: Basic {pat_encoded}',
                '-H', 'Content-Type: application/json',
                '-H', 'User-Agent: ADO-Sync-Analyzer/1.0',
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
                        
                elif http_code == '401':
                    print("❌ Erro de autenticação - PAT inválido ou sem permissões")
                elif http_code == '404':
                    print("❌ Organização não encontrada")
                elif http_code == '403':
                    print("❌ Acesso negado - verifique as permissões do PAT")
                else:
                    print(f"❌ Status inesperado: {http_code}")
                    print(f"📄 Resposta: {response_body[:300]}...")
            
            if result.stderr:
                print(f"⚠️  Erro curl: {result.stderr}")
                
        except subprocess.TimeoutExpired:
            print("❌ Timeout na conexão")
        except Exception as e:
            print(f"❌ Erro no teste: {e}")
    
    return False

if __name__ == "__main__":
    asyncio.run(update_and_test_pat())