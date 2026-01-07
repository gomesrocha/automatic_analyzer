#!/usr/bin/env python3
"""
Script para debugar a conexão com o Azure DevOps.
"""

import asyncio
import sys
import os
import json
import base64

# Add the app directory to the path
sys.path.insert(0, '/app')

async def test_ado_connection():
    """Test Azure DevOps connection."""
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
            print(f"PAT: {client.pat[:10]}..." if client.pat else "No PAT")
            print(f"Active: {client.is_active}")
            
            # Test using the existing ADO client
            try:
                from app.infrastructure.ado.client import AdoClient
                
                ado_client = AdoClient(
                    organization=client.organization,
                    pat=client.pat
                )
                
                print(f"\nTesting ADO connection...")
                projects = await ado_client.get_projects()
                print(f"Found {len(projects)} projects:")
                for project in projects[:3]:  # Show first 3 projects
                    print(f"  - {project.get('name', 'Unknown')} (ID: {project.get('id', 'Unknown')})")
                    
            except Exception as e:
                print(f"ADO Client test failed: {e}")
                
                # Try manual connection test
                print(f"\nTrying manual connection test...")
                
                # Encode PAT for Basic auth
                pat_encoded = base64.b64encode(f":{client.pat}".encode()).decode()
                
                base_url = f"https://dev.azure.com/{client.organization}"
                projects_url = f"{base_url}/_apis/projects?api-version=7.0"
                
                print(f"URL: {projects_url}")
                print(f"PAT (first 10 chars): {client.pat[:10]}...")
                
                # Use curl to test
                import subprocess
                try:
                    result = subprocess.run([
                        'curl', '-s', '-H', f'Authorization: Basic {pat_encoded}',
                        '-H', 'Content-Type: application/json',
                        projects_url
                    ], capture_output=True, text=True, timeout=30)
                    
                    print(f"Curl exit code: {result.returncode}")
                    if result.stdout:
                        print(f"Response: {result.stdout[:500]}...")
                    if result.stderr:
                        print(f"Error: {result.stderr}")
                        
                except Exception as curl_error:
                    print(f"Curl test failed: {curl_error}")
            
            break
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_ado_connection())