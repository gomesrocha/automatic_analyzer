#!/bin/bash

# Script unificado para deploy das atualizações INVEST
# Detecta automaticamente Docker ou Podman
# Uso: ./scripts/deploy-invest.sh [tag]

set -e

# Configuração
TAG=${1:-invest-v2.1}

echo "🚀 Deploy das Atualizações INVEST - Versão ${TAG}"
echo "=================================================="

# Detectar container runtime disponível
detect_runtime() {
    if command -v podman &> /dev/null; then
        echo "🐙 Podman detectado"
        return 0
    elif command -v docker &> /dev/null; then
        echo "🐳 Docker detectado"
        return 1
    else
        echo "❌ Nem Docker nem Podman encontrados!"
        echo "   Instale um dos dois para continuar"
        exit 1
    fi
}

# Verificar pré-requisitos
check_prerequisites() {
    echo "🔍 Verificando pré-requisitos..."
    
    # Verificar se estamos no diretório correto
    if [ ! -f "Dockerfile" ]; then
        echo "❌ Dockerfile não encontrado!"
        echo "   Execute este script a partir do diretório raiz do projeto"
        exit 1
    fi
    
    # Verificar se curl está disponível
    if ! command -v curl &> /dev/null; then
        echo "❌ curl não encontrado!"
        echo "   Instale curl para verificação de saúde"
        exit 1
    fi
    
    echo "✅ Pré-requisitos verificados"
}

# Executar deploy
deploy() {
    local runtime=$1
    
    if [ $runtime -eq 0 ]; then
        # Usar Podman
        echo "🐙 Executando deploy com Podman..."
        chmod +x scripts/restart-podman.sh
        ./scripts/restart-podman.sh ${TAG}
    else
        # Usar Docker
        echo "🐳 Executando deploy com Docker..."
        chmod +x scripts/restart-docker.sh
        ./scripts/restart-docker.sh ${TAG}
    fi
}

# Mostrar resumo das atualizações
show_updates_summary() {
    echo ""
    echo "📋 Resumo das Atualizações INVEST Implementadas:"
    echo "=============================================="
    echo ""
    echo "🎯 Frontend:"
    echo "   ✅ Templates priorizando INVEST sobre métricas legadas"
    echo "   ✅ Interface educativa com explicações dos critérios"
    echo "   ✅ Migração suave de dados legados"
    echo "   ✅ Botões de upgrade para análises antigas"
    echo ""
    echo "🔧 Backend:"
    echo "   ✅ Endpoints INVEST com fallback para dados legados"
    echo "   ✅ Validação automática de acceptance criteria"
    echo "   ✅ Score capping para stories sem critérios"
    echo "   ✅ Health checks específicos para INVEST"
    echo ""
    echo "🚀 Funcionalidades:"
    echo "   ✅ Análise INVEST completa (I-N-V-E-S-T)"
    echo "   ✅ Sync incremental otimizado"
    echo "   ✅ Geração melhorada de NFRs e casos de teste"
    echo "   ✅ Monitoramento de performance"
    echo ""
    echo "📊 Benefícios:"
    echo "   ✅ Padronização com critérios da indústria"
    echo "   ✅ Melhor qualidade de user stories"
    echo "   ✅ NFRs e testes mais precisos"
    echo "   ✅ Interface moderna e intuitiva"
}

# Executar testes pós-deploy
run_post_deploy_tests() {
    echo ""
    echo "🧪 Executando testes pós-deploy..."
    
    # Teste básico de conectividade
    echo "🔗 Testando conectividade básica..."
    if curl -f http://localhost:8000/health > /dev/null 2>&1; then
        echo "✅ Conectividade básica OK"
    else
        echo "❌ Falha na conectividade básica"
        return 1
    fi
    
    # Teste INVEST
    echo "⭐ Testando funcionalidades INVEST..."
    if curl -f http://localhost:8000/health/invest > /dev/null 2>&1; then
        echo "✅ INVEST funcional"
    else
        echo "⚠️  INVEST com problemas"
    fi
    
    # Teste Sync
    echo "🔄 Testando sync incremental..."
    if curl -f http://localhost:8000/health/sync > /dev/null 2>&1; then
        echo "✅ Sync incremental funcional"
    else
        echo "⚠️  Sync incremental com problemas"
    fi
    
    echo "✅ Testes pós-deploy concluídos"
}

# Função principal
main() {
    echo "🎯 Iniciando deploy das atualizações INVEST..."
    
    # Verificar pré-requisitos
    check_prerequisites
    
    # Detectar runtime
    detect_runtime
    local runtime_type=$?
    
    # Mostrar resumo das atualizações
    show_updates_summary
    
    # Confirmar deploy
    echo ""
    read -p "🚀 Continuar com o deploy? (y/N): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo "❌ Deploy cancelado pelo usuário"
        exit 0
    fi
    
    # Executar deploy
    deploy $runtime_type
    
    # Executar testes
    run_post_deploy_tests
    
    echo ""
    echo "🎉 Deploy das atualizações INVEST concluído com sucesso!"
    echo ""
    echo "🌐 Acesse: http://localhost:8000/web/dashboard"
    echo "📚 Documentação: http://localhost:8000/docs"
}

# Executar função principal
main "$@"