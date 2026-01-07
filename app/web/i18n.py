"""Internationalization support for Cognisys web interface."""

from typing import Dict, Any
from flask import request

# Translations dictionary
TRANSLATIONS = {
    "pt-br": {
        # Navigation
        "dashboard": "Dashboard",
        "stories": "Histórias",
        "nfr_generator": "Gerador de RNF",
        "test_cases": "Casos de Teste",
        "story_analysis": "Análise de Histórias",
        "ai_powered_analysis": "Análise com IA",
        
        # Dashboard
        "system_status": "Status do Sistema",
        "llm_status": "Status da IA",
        "total_stories": "Total de Histórias",
        "nfrs_generated": "RNFs Gerados",
        "project_selection": "Seleção de Projeto",
        "select_project": "Selecionar Projeto:",
        "load_project_data": "Carregar Dados do Projeto",
        "processing_status": "Status do Processamento",
        "no_active_processing": "Nenhum processamento ativo",
        "quick_actions": "Ações Rápidas",
        "browse_stories": "Navegar Histórias",
        "generate_nfrs": "Gerar RNFs",
        "generate_tests": "Gerar Testes",
        "analyze_stories": "Analisar Histórias",
        "refresh": "Atualizar",
        
        # Stories
        "user_stories": "Histórias de Usuário",
        "bulk_process": "Processamento em Lote",
        "available_stories": "Histórias Disponíveis",
        "no_stories_found": "Nenhuma história encontrada",
        "try_syncing": "Tente sincronizar com o ADO para carregar histórias.",
        "sync_stories": "Sincronizar Histórias",
        "story_details": "Detalhes da História",
        "title": "Título",
        "description": "Descrição",
        "acceptance_criteria": "Critérios de Aceitação",
        "work_item_type": "Tipo de Item de Trabalho",
        "quality": "Qualidade",
        "actions": "Ações",
        "analyze": "Analisar",
        "view": "Visualizar",
        "reprocess": "Reprocessar",
        "no_title": "Sem título",
        "no_description": "Sem descrição",
        "not_specified": "Não especificado",
        "unknown": "Desconhecido",
        
        # NFR Generator
        "nfr_generator_title": "Gerador de Requisitos Não-Funcionais",
        "generate_nfr": "Gerar RNFs",
        "story_id": "ID da História",
        "story_id_help": "Digite o ID da história para gerar RNFs",
        "categories_optional": "Categorias (Opcional)",
        "categories_help": "Lista separada por vírgulas das categorias de RNF para focar",
        "force_regenerate": "Forçar regeneração (ignorar RNFs existentes)",
        "nfr_categories": "Categorias de RNF",
        "performance": "Performance",
        "security": "Segurança",
        "usability": "Usabilidade",
        "reliability": "Confiabilidade",
        "scalability": "Escalabilidade",
        "maintainability": "Manutenibilidade",
        "load_example": "Carregar Exemplo",
        
        # Test Case Generator
        "test_case_generator_title": "Gerador de Casos de Teste",
        "generate_test_cases": "Gerar Casos de Teste",
        "test_types_optional": "Tipos de Teste (Opcional)",
        "test_types_help": "Lista separada por vírgulas dos tipos de teste para gerar",
        "test_types": "Tipos de Teste",
        "positive_tests": "Testes Positivos",
        "negative_tests": "Testes Negativos",
        "edge_cases": "Casos Extremos",
        "security_tests": "Testes de Segurança",
        "performance_tests": "Testes de Performance",
        
        # Analysis
        "story_analysis_title": "Análise de Qualidade da História",
        "analyze_story": "Analisar História",
        "analysis_criteria": "Critérios INVEST",
        "clarity_readability": "Clareza e Legibilidade",
        "completeness": "Completude",
        "testability": "Testabilidade",
        "user_value": "Valor para o Usuário",
        "technical_feasibility": "Viabilidade Técnica",\n        "independent": "Independente",\n        "negotiable": "Negociável", \n        "valuable": "Valioso",\n        "estimable": "Estimável",\n        "small": "Pequeno",\n        "testable": "Testável",\n        "invest_score": "Pontuação INVEST",
        
        # Results
        "nfr_results": "Resultados dos RNFs",
        "test_case_results": "Resultados dos Casos de Teste",
        "analysis_results": "Resultados da Análise",
        "summary": "Resumo",
        "generated_nfrs": "Requisitos Não-Funcionais Gerados",
        "generated_test_cases": "Casos de Teste Gerados",
        "overall_quality_score": "Pontuação Geral de Qualidade",
        "suggestions_improvement": "Sugestões para Melhoria",
        "issues_found": "Problemas Encontrados",
        "analysis_details": "Detalhes da Análise",
        "next_steps": "Próximos Passos",
        "back_to_generator": "Voltar ao Gerador",
        "regenerate": "Regenerar",
        
        # Common
        "loading": "Carregando...",
        "processing": "Processando...",
        "error": "Erro",
        "success": "Sucesso",
        "cancel": "Cancelar",
        "save": "Salvar",
        "close": "Fechar",
        "confirm": "Confirmar",
        "yes": "Sim",
        "no": "Não",
        "online": "Online",
        "offline": "Offline",
        "healthy": "Saudável",
        "issues": "Problemas",
        "high": "Alto",
        "medium": "Médio",
        "low": "Baixo",
        "priority": "Prioridade",
        "category": "Categoria",
        "metric": "Métrica",
        "model_version": "Versão do Modelo",
        "generated_at": "Gerado em",
        "ai_generated": "Gerado por IA",
        
        # Pagination
        "showing": "Mostrando",
        "to": "até",
        "of": "de",
        "stories_text": "histórias",
        "previous": "Anterior",
        "next": "Próximo",
        
        # Messages
        "no_nfrs_generated": "Nenhum RNF gerado",
        "no_test_cases_generated": "Nenhum caso de teste gerado",
        "no_analysis_available": "Nenhuma análise disponível",
        "error_occurred": "Ocorreu um erro",
        "try_again_later": "Tente novamente mais tarde",
        "check_story_content": "Verifique se a história tem conteúdo suficiente",
        "processing_may_take_time": "Isso pode levar alguns momentos com o processamento da IA...",
        
        # Language
        "language": "Idioma",
        "portuguese": "Português",
        "english": "Inglês"
    },
    
    "en": {
        # Navigation
        "dashboard": "Dashboard",
        "stories": "Stories",
        "nfr_generator": "NFR Generator",
        "test_cases": "Test Cases",
        "story_analysis": "Story Analysis",
        "ai_powered_analysis": "AI-Powered Analysis",
        
        # Dashboard
        "system_status": "System Status",
        "llm_status": "AI Status",
        "total_stories": "Total Stories",
        "nfrs_generated": "NFRs Generated",
        "project_selection": "Project Selection",
        "select_project": "Select Project:",
        "load_project_data": "Load Project Data",
        "processing_status": "Processing Status",
        "no_active_processing": "No active processing tasks",
        "quick_actions": "Quick Actions",
        "browse_stories": "Browse Stories",
        "generate_nfrs": "Generate NFRs",
        "generate_tests": "Generate Tests",
        "analyze_stories": "Analyze Stories",
        "refresh": "Refresh",
        
        # Stories
        "user_stories": "User Stories",
        "bulk_process": "Bulk Process",
        "available_stories": "Available Stories",
        "no_stories_found": "No stories found",
        "try_syncing": "Try syncing with ADO to load stories.",
        "sync_stories": "Sync Stories",
        "story_details": "Story Details",
        "title": "Title",
        "description": "Description",
        "acceptance_criteria": "Acceptance Criteria",
        "work_item_type": "Work Item Type",
        "quality": "Quality",
        "actions": "Actions",
        "analyze": "Analyze",
        "view": "View",
        "reprocess": "Reprocess",
        "no_title": "No title",
        "no_description": "No description",
        "not_specified": "Not specified",
        "unknown": "Unknown",
        
        # NFR Generator
        "nfr_generator_title": "Generate Non-Functional Requirements",
        "generate_nfr": "Generate NFRs",
        "story_id": "Story ID",
        "story_id_help": "Enter the ID of the story to generate NFRs for",
        "categories_optional": "Categories (Optional)",
        "categories_help": "Comma-separated list of NFR categories to focus on",
        "force_regenerate": "Force regenerate (ignore existing NFRs)",
        "nfr_categories": "NFR Categories",
        "performance": "Performance",
        "security": "Security",
        "usability": "Usability",
        "reliability": "Reliability",
        "scalability": "Scalability",
        "maintainability": "Maintainability",
        "load_example": "Load Example",
        
        # Test Case Generator
        "test_case_generator_title": "Generate Test Cases",
        "generate_test_cases": "Generate Test Cases",
        "test_types_optional": "Test Types (Optional)",
        "test_types_help": "Comma-separated list of test types to generate",
        "test_types": "Test Types",
        "positive_tests": "Positive Tests",
        "negative_tests": "Negative Tests",
        "edge_cases": "Edge Cases",
        "security_tests": "Security Tests",
        "performance_tests": "Performance Tests",
        
        # Analysis
        "story_analysis_title": "Analyze User Story Quality",
        "analyze_story": "Analyze Story",
        "analysis_criteria": "INVEST Criteria",
        "clarity_readability": "Clarity & Readability",
        "completeness": "Completeness",
        "testability": "Testability",
        "user_value": "User Value",
        "technical_feasibility": "Technical Feasibility",\n        "independent": "Independent",\n        "negotiable": "Negotiable", \n        "valuable": "Valuable",\n        "estimable": "Estimable",\n        "small": "Small",\n        "testable": "Testable",\n        "invest_score": "INVEST Score",
        
        # Results
        "nfr_results": "NFR Results",
        "test_case_results": "Test Case Results",
        "analysis_results": "Analysis Results",
        "summary": "Summary",
        "generated_nfrs": "Generated Non-Functional Requirements",
        "generated_test_cases": "Generated Test Cases",
        "overall_quality_score": "Overall Quality Score",
        "suggestions_improvement": "Suggestions for Improvement",
        "issues_found": "Issues Found",
        "analysis_details": "Analysis Details",
        "next_steps": "Next Steps",
        "back_to_generator": "Back to Generator",
        "regenerate": "Regenerate",
        
        # Common
        "loading": "Loading...",
        "processing": "Processing...",
        "error": "Error",
        "success": "Success",
        "cancel": "Cancel",
        "save": "Save",
        "close": "Close",
        "confirm": "Confirm",
        "yes": "Yes",
        "no": "No",
        "online": "Online",
        "offline": "Offline",
        "healthy": "Healthy",
        "issues": "Issues",
        "high": "High",
        "medium": "Medium",
        "low": "Low",
        "priority": "Priority",
        "category": "Category",
        "metric": "Metric",
        "model_version": "Model Version",
        "generated_at": "Generated at",
        "ai_generated": "AI Generated",
        
        # Pagination
        "showing": "Showing",
        "to": "to",
        "of": "of",
        "stories_text": "stories",
        "previous": "Previous",
        "next": "Next",
        
        # Messages
        "no_nfrs_generated": "No NFRs generated",
        "no_test_cases_generated": "No test cases generated",
        "no_analysis_available": "No analysis available",
        "error_occurred": "An error occurred",
        "try_again_later": "Try again later",
        "check_story_content": "Check if the story has sufficient content",
        "processing_may_take_time": "This may take a few moments with AI processing...",
        
        # Language
        "language": "Language",
        "portuguese": "Portuguese",
        "english": "English"
    }
}

def get_language_from_request() -> str:
    """Get language from request (cookie, header, or default to pt-br)."""
    # Try to get from cookie first
    try:
        from flask import request
        if hasattr(request, 'cookies') and 'language' in request.cookies:
            lang = request.cookies.get('language', 'pt-br')
            if lang in TRANSLATIONS:
                return lang
    except:
        pass
    
    # Default to Portuguese
    return 'pt-br'

def t(key: str, lang: str = None) -> str:
    """Translate a key to the specified language."""
    if lang is None:
        lang = get_language_from_request()
    
    if lang not in TRANSLATIONS:
        lang = 'pt-br'  # Fallback to Portuguese
    
    return TRANSLATIONS[lang].get(key, key)

def get_translations(lang: str = None) -> Dict[str, Any]:
    """Get all translations for a language."""
    if lang is None:
        lang = get_language_from_request()
    
    if lang not in TRANSLATIONS:
        lang = 'pt-br'
    
    return TRANSLATIONS[lang]