#!/bin/bash

# Script para rebuild e restart do Docker com as atualizações INVEST
# Uso: ./scripts/restart-docker.sh [tag]

set -e

# Configuração
IMAGE_NAME="ado-sync-analyzer"
TAG=${1:-invest-v2.1}
FULL_IMAGE_NAME="${IMAGE_NAME}:${TAG}"
CONTAINER_NAME="ado-analyzer-container"

echo "🚀 Iniciando rebuild e restart do Docker com atualizações INVEST"
echo "📦 Imagem: ${FULL_IMAGE_NAME}"
echo "🐳 Container: ${CONTAINER_NAME}"

# Função para cleanup
cleanup() {
    echo "🧹 Fazendo cleanup..."
    
    # Parar container se estiver rodando
    if docker ps -q -f name=${CONTAINER_NAME} | grep -q .; then
        echo "⏹️  Parando container existente..."
        docker stop ${CONTAINER_NAME}
    fi
    
    # Remover container se existir
    if docker ps -aq -f name=${CONTAINER_NAME} | grep -q .; then
        echo "🗑️  Removendo container existente..."
        docker rm ${CONTAINER_NAME}
    fi
}

# Fazer cleanup inicial
cleanup

# Build da nova imagem
echo "🔨 Construindo nova imagem Docker..."
docker build -t "${FULL_IMAGE_NAME}" .

if [ $? -eq 0 ]; then
    echo "✅ Imagem construída com sucesso!"
else
    echo "❌ Erro ao construir imagem"
    exit 1
fi

# Verificar se existe arquivo .env
if [ ! -f ".env" ]; then
    echo "⚠️  Arquivo .env não encontrado. Criando exemplo..."
    cp .env.v2.example .env
    echo "📝 Edite o arquivo .env com suas configurações antes de continuar"
    echo "   Principais variáveis:"
    echo "   - DATABASE_URL"
    echo "   - LLM_MODEL_PATH"
    echo "   - ADO_PAT (se usar Azure DevOps)"
    read -p "Pressione Enter após configurar o .env..."
fi

# Executar container
echo "🚀 Iniciando novo container..."
docker run -d \
    --name ${CONTAINER_NAME} \
    -p 8000:8000 \
    -v $(pwd)/data:/app/data \
    -v $(pwd)/reports:/app/reports \
    -v $(pwd)/models:/app/models \
    --env-file .env \
    "${FULL_IMAGE_NAME}"

if [ $? -eq 0 ]; then
    echo "✅ Container iniciado com sucesso!"
else
    echo "❌ Erro ao iniciar container"
    exit 1
fi

# Aguardar inicialização
echo "⏳ Aguardando inicialização do serviço..."
sleep 15

# Verificar saúde do serviço
echo "🏥 Verificando saúde do serviço..."
for i in {1..10}; do
    if curl -f http://localhost:8000/health > /dev/null 2>&1; then
        echo "✅ Serviço está saudável!"
        break
    else
        echo "⏳ Tentativa $i/10 - aguardando..."
        sleep 5
    fi
    
    if [ $i -eq 10 ]; then
        echo "❌ Serviço não respondeu após 10 tentativas"
        echo "📋 Logs do container:"
        docker logs ${CONTAINER_NAME}
        exit 1
    fi
done

# Verificar funcionalidades INVEST
echo "🌟 Verificando funcionalidades INVEST..."
if curl -f http://localhost:8000/health/invest > /dev/null 2>&1; then
    echo "✅ INVEST health check passou!"
else
    echo "⚠️  INVEST health check falhou - verificar logs"
fi

# Mostrar informações finais
echo ""
echo "🎉 Deploy concluído com sucesso!"
echo ""
echo "📊 Informações do serviço:"
echo "   🌐 URL: http://localhost:8000"
echo "   🏥 Health: http://localhost:8000/health"
echo "   ⭐ INVEST: http://localhost:8000/health/invest"
echo "   📈 Dashboard: http://localhost:8000/web/dashboard"
echo ""
echo "🔧 Comandos úteis:"
echo "   📋 Ver logs: docker logs ${CONTAINER_NAME}"
echo "   ⏹️  Parar: docker stop ${CONTAINER_NAME}"
echo "   🔄 Restart: docker restart ${CONTAINER_NAME}"
echo "   🗑️  Remover: docker rm -f ${CONTAINER_NAME}"
echo ""
echo "🌟 Funcionalidades INVEST ativas:"
echo "   ✅ Análise INVEST de user stories"
echo "   ✅ Migração automática de dados legados"
echo "   ✅ Interface atualizada com critérios INVEST"
echo "   ✅ Geração melhorada de NFRs e casos de teste"