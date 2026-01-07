#!/usr/bin/env python3
"""Simple debug test for report generation."""
import asyncio
import logging
import sys
import os

# Add the app directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories import RepositoryFactory

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

async def test_simple_operations():
    """Test simple database operations to isolate the greenlet issue."""
    print("🔍 Testando operações simples do banco...")
    
    async for session in get_db_session():
        try:
            print("✅ Sessão do banco criada")
            
            repository_factory = RepositoryFactory(session)
            print("✅ RepositoryFactory criado")
            
            project_repo = repository_factory.project_repository()
            print("✅ ProjectRepository criado")
            
            # Test simple query
            print("🔄 Testando query simples...")
            project = await project_repo.get_by_id(1)
            if project:
                print(f"✅ Projeto encontrado: {project.name}")
            else:
                print("❌ Projeto não encontrado")
                
            # Test report repository
            print("🔄 Testando ReportRepository...")
            report_repo = repository_factory.report_repository()
            print("✅ ReportRepository criado")
            
            # Try to create a simple report
            print("🔄 Tentando criar relatório simples...")
            report = await report_repo.create_report(
                project_id=1,
                report_type="test",
                title="Teste Debug",
                description="Teste para debug do greenlet"
            )
            print(f"✅ Relatório criado com ID: {report.id}")
            
        except Exception as e:
            print(f"❌ Erro: {e}")
            import traceback
            traceback.print_exc()
        finally:
            break

if __name__ == "__main__":
    asyncio.run(test_simple_operations())