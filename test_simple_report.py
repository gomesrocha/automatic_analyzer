#!/usr/bin/env python3
"""Test simple report generation to isolate greenlet issues."""

import asyncio
import logging
from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories import RepositoryFactory

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_simple_report():
    """Test simple report generation without complex dependencies."""
    
    async for session in get_db_session():
        print("🔍 Testando geração simples de relatório...")
        
        try:
            repository_factory = RepositoryFactory(session)
            
            # Get basic data
            project_repo = repository_factory.project_repository()
            projects = await project_repo.get_by_client(1)
            
            if not projects:
                print("❌ Nenhum projeto encontrado")
                return
            
            project = projects[0]
            print(f"📋 Projeto: {project.name}")
            
            # Get stories with analyses
            story_repo = repository_factory.story_repository()
            stories = await story_repo.get_by_project(project.id)
            print(f"📚 Stories: {len(stories)}")
            
            # Get analyses
            analysis_repo = repository_factory.analysis_repository()
            analyzed_stories = []
            
            for story in stories[:5]:
                analyses = await analysis_repo.get_by_story(story.id)
                if analyses:
                    analyzed_stories.append({
                        'story': story,
                        'analysis': analyses[0]
                    })
            
            print(f"📊 Stories analisadas: {len(analyzed_stories)}")
            
            # Create simple report data
            report_data = {
                'project': {
                    'name': project.name,
                    'id': project.id
                },
                'summary': {
                    'total_stories': len(stories),
                    'analyzed_stories': len(analyzed_stories),
                    'avg_score': sum(item['analysis'].overall_score for item in analyzed_stories) / len(analyzed_stories) if analyzed_stories else 0
                },
                'stories': []
            }
            
            for item in analyzed_stories:
                story_data = {
                    'title': item['story'].title,
                    'score': item['analysis'].overall_score,
                    'ado_id': item['story'].ado_id
                }
                report_data['stories'].append(story_data)
            
            print(f"✅ Dados do relatório preparados:")
            print(f"   - Projeto: {report_data['project']['name']}")
            print(f"   - Total stories: {report_data['summary']['total_stories']}")
            print(f"   - Stories analisadas: {report_data['summary']['analyzed_stories']}")
            print(f"   - Score médio: {report_data['summary']['avg_score']:.1f}")
            
            # Test simple HTML generation (without file operations)
            html_content = f"""
            <html>
            <head><title>Relatório - {report_data['project']['name']}</title></head>
            <body>
                <h1>Relatório de Qualidade</h1>
                <h2>Projeto: {report_data['project']['name']}</h2>
                <p>Total de Stories: {report_data['summary']['total_stories']}</p>
                <p>Stories Analisadas: {report_data['summary']['analyzed_stories']}</p>
                <p>Score Médio: {report_data['summary']['avg_score']:.1f}</p>
                <h3>Stories:</h3>
                <ul>
            """
            
            for story in report_data['stories'][:5]:
                html_content += f"<li>{story['title'][:50]} - Score: {story['score']}</li>"
            
            html_content += """
                </ul>
            </body>
            </html>
            """
            
            print(f"✅ HTML gerado com sucesso ({len(html_content)} caracteres)")
            
        except Exception as e:
            print(f"❌ Erro: {e}")
            import traceback
            traceback.print_exc()
        
        break

if __name__ == "__main__":
    asyncio.run(test_simple_report())