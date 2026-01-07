#!/usr/bin/env python3
"""
Script para verificar e corrigir a criptografia do PAT.
"""

import asyncio
import sys
import os
import base64

# Add the app directory to the path
sys.path.insert(0, '/app')

async def fix_pat_encryption():
    """Fix PAT encryption issue."""
    try:
        from app.infrastructure.persistence.database import get_db_session
        from app.infrastructure.persistence.repositories import RepositoryFactory
        
        # Get database session
        async for session in get_db_session():
            repository_factory = RepositoryFactory(session)
            client_repo = repository_factory.client_repository()
            
            # Get client 1
            client = await client_repo.get_by_id(1)
            if not client:
                print("Client 1 not found")
                return
            
            print(f"Client: {client.name}")
            print(f"Organization: {client.organization}")
            print(f"Current PAT: {client.pat[:20]}...")
            
            # Check if PAT is encrypted (starts with gAAAAAB)
            if client.pat.startswith('gAAAAAB'):
                print("PAT appears to be encrypted with Fernet")
                
                # Try to decrypt using the security module
                try:
                    from app.infrastructure.security.encryption import secret_manager
                    decrypted_pat = secret_manager.decrypt_pat(client.pat)
                    print(f"Decrypted PAT: {decrypted_pat[:20]}...")
                    
                    # Test the decrypted PAT
                    await test_pat(client.organization, decrypted_pat)
                    
                except Exception as e:
                    print(f"Failed to decrypt PAT: {e}")
                    print("You may need to update the PAT in the database")
                    
            else:
                print("PAT doesn't appear to be encrypted")
                await test_pat(client.organization, client.pat)
            
            break
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

async def test_pat(organization, pat):
    """Test PAT with Azure DevOps API."""
    print(f"\nTesting PAT with organization: {organization}")
    
    # Encode PAT for Basic auth (empty username, PAT as password)
    pat_encoded = base64.b64encode(f":{pat}".encode()).decode()
    
    base_url = f"https://dev.azure.com/{organization}"
    projects_url = f"{base_url}/_apis/projects?api-version=7.0"
    
    print(f"URL: {projects_url}")
    
    # Use curl to test
    import subprocess
    try:
        result = subprocess.run([
            'curl', '-s', '-w', '\\nHTTP_CODE:%{http_code}\\n',
            '-H', f'Authorization: Basic {pat_encoded}',
            '-H', 'Content-Type: application/json',
            projects_url
        ], capture_output=True, text=True, timeout=30)
        
        print(f"Curl exit code: {result.returncode}")
        
        if result.stdout:
            lines = result.stdout.strip().split('\\n')
            http_code = None
            response_body = ""
            
            for line in lines:
                if line.startswith('HTTP_CODE:'):
                    http_code = line.split(':')[1]
                else:
                    response_body += line + "\\n"
            
            print(f"HTTP Status: {http_code}")
            
            if http_code == '200':
                print("✅ PAT is working correctly!")
                print(f"Response preview: {response_body[:200]}...")
            elif http_code == '401':
                print("❌ Authentication failed - PAT may be invalid or expired")
            elif http_code == '404':
                print("❌ Organization not found - check organization name")
            else:
                print(f"❌ Unexpected status code: {http_code}")
                print(f"Response: {response_body[:500]}...")
        
        if result.stderr:
            print(f"Curl error: {result.stderr}")
            
    except Exception as curl_error:
        print(f"Curl test failed: {curl_error}")

if __name__ == "__main__":
    asyncio.run(fix_pat_encryption())