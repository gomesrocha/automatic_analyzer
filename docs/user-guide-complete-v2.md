# ADO Sync Analyzer V2 - Guia Completo do Usuário

## 🎯 **Visão Geral**

O ADO Sync Analyzer V2 é uma plataforma completa para análise e geração automática de requisitos não-funcionais (NFRs) e casos de teste para User Stories do Azure DevOps.

### ✨ **Principais Funcionalidades**

- **Interface Web Intuitiva**: Dashboard moderno para gerenciar stories, NFRs e casos de teste
- **API REST Completa**: Endpoints para integração com outras ferramentas
- **Geração Automática de NFRs**: IA para criar requisitos não-funcionais baseados nas stories
- **Geração de Casos de Teste**: Criação automática de cenários de teste positivos, negativos e edge cases
- **Análise de Qualidade**: Avaliação automática da qualidade das User Stories
- **Relatórios Avançados**: Geração de relatórios detalhados de projetos
- **Monitoramento LLM**: Acompanhamento de performance dos modelos de IA

## 🚀 **Início Rápido**

### Usando Docker (Recomendado)

```bash
# 1. Baixar a imagem do DockerHub
docker pull fabiorogeriosj/ado-sync-analyzer:v2

# 2. Executar o container
docker run -d \
  --name ado-analyzer \
  -p 8003:8000 \
  -p 8002:8001 \
  -e DATABASE_URL="sqlite:///app/data/ado_sync.db" \
  -e OLLAMA_BASE_URL="http://host.docker.internal:11434" \
  -v ado_data:/app/data \
  -v ado_reports:/app/reports \
  fabiorogeriosj/ado-sync-analyzer:v2
```

### Usando Docker Compose

```yaml
version: '3.8'
services:
  ado-sync-analyzer:
    image: fabiorogeriosj/ado-sync-analyzer:v2
    ports:
      - "8003:8000"  # API e Web Interface
      - "8002:8001"  # Métricas
    environment:
      - DATABASE_URL=sqlite:///app/data/ado_sync.db
      - OLLAMA_BASE_URL=http://host.docker.internal:11434
      - ENVIRONMENT=production
    volumes:
      - ado_data:/app/data
      - ado_reports:/app/reports
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3

volumes:
  ado_data:
  ado_reports:
```

## 🌐 **Interface Web**

### Acessando a Interface

Após iniciar o container, acesse:
- **Interface Web**: http://localhost:8003/web/
- **API Docs**: http://localhost:8003/docs
- **Health Check**: http://localhost:8003/health

### Dashboard Principal

O dashboard oferece:
- **Status do Sistema**: Monitoramento em tempo real
- **Métricas Rápidas**: Contadores de stories, NFRs e casos de teste
- **Ações Rápidas**: Links diretos para funcionalidades principais

### Gerenciamento de Stories

1. **Navegar para Stories**: `/web/stories`
2. **Visualizar Lista**: Todas as stories sincronizadas do ADO
3. **Ações Disponíveis**:
   - Gerar NFRs para uma story
   - Gerar casos de teste
   - Visualizar detalhes da story

### Geração de NFRs

1. **Acessar Gerador**: `/web/nfr`
2. **Preencher Formulário**:
   - **Story ID**: ID da story para análise
   - **Categorias** (opcional): Performance, Security, Usability, etc.
   - **Regenerar**: Forçar nova geração ignorando cache
3. **Visualizar Resultados**: NFRs organizados por categoria e prioridade

### Geração de Casos de Teste

1. **Acessar Gerador**: `/web/test-cases`
2. **Configurar Geração**:
   - **Story ID**: ID da story
   - **Tipos de Teste** (opcional): Positive, Negative, Edge
   - **Regenerar**: Criar novos casos ignorando existentes
3. **Analisar Resultados**: Casos de teste com steps detalhados

## 🔌 **API REST**

### Endpoints Principais

#### Stories
```bash
# Listar stories
GET /stories?project_id=1&limit=10

# Obter story específica
GET /stories/{story_id}

# Sincronizar stories do ADO
POST /sync/stories
```

#### NFRs (Requisitos Não-Funcionais)
```bash
# Gerar NFRs para uma story
POST /stories/{story_id}/nfr
Content-Type: application/json
{
  "categories": ["Performance", "Security"],
  "regenerate": false
}

# Listar NFRs de uma story
GET /stories/{story_id}/nfr

# Obter resumo de NFRs
GET /stories/{story_id}/nfr/summary
```

#### Casos de Teste
```bash
# Gerar casos de teste
POST /stories/{story_id}/test-cases
Content-Type: application/json
{
  "test_types": ["Positive", "Negative"],
  "regenerate": false
}

# Listar casos de teste
GET /stories/{story_id}/test-cases

# Obter resumo de casos de teste
GET /stories/{story_id}/test-cases/summary
```

#### Análise de Qualidade
```bash
# Analisar qualidade de uma story
POST /stories/{story_id}/analyze

# Obter análise existente
GET /stories/{story_id}/analysis
```

#### Relatórios
```bash
# Gerar relatório de projeto
POST /reports/projects/{project_id}

# Listar relatórios
GET /reports/projects/{project_id}

# Download de relatório
GET /reports/{report_id}/download
```

### Exemplos de Uso da API

#### Exemplo 1: Gerar NFRs Completos
```bash
curl -X POST "http://localhost:8003/stories/123/nfr" \
  -H "Content-Type: application/json" \
  -d '{
    "categories": ["Performance", "Security", "Usability"],
    "regenerate": true
  }'
```

#### Exemplo 2: Gerar Casos de Teste Específicos
```bash
curl -X POST "http://localhost:8003/stories/124/test-cases" \
  -H "Content-Type: application/json" \
  -d '{
    "test_types": ["Positive", "Negative", "Edge"],
    "regenerate": false
  }'
```

#### Exemplo 3: Análise Completa de Story
```bash
# 1. Analisar qualidade
curl -X POST "http://localhost:8003/stories/125/analyze"

# 2. Gerar NFRs
curl -X POST "http://localhost:8003/stories/125/nfr" \
  -H "Content-Type: application/json" \
  -d '{"regenerate": true}'

# 3. Gerar casos de teste
curl -X POST "http://localhost:8003/stories/125/test-cases" \
  -H "Content-Type: application/json" \
  -d '{"regenerate": true}'

# 4. Obter resumo completo
curl "http://localhost:8003/stories/125/analysis"
```

## ⚙️ **Configuração Avançada**

### Variáveis de Ambiente

```bash
# Banco de Dados
DATABASE_URL=sqlite:///app/data/ado_sync.db

# LLM Configuration
OLLAMA_BASE_URL=http://localhost:11434
LLM_MODEL_NAME=llama3.2:3b
LLM_CONTEXT_LENGTH=4096
LLM_THREADS=4

# ADO Configuration
ADO_ORGANIZATION=your-org
ADO_PROJECT=your-project
ADO_PAT=your-personal-access-token

# Cache Configuration
CACHE_ENABLED=true
CACHE_TYPE=memory
CACHE_MAX_SIZE_MB=256

# Reports Configuration
REPORTS_OUTPUT_DIR=/app/reports
REPORTS_ENABLE_BACKGROUND_GENERATION=true

# Security
API_KEY_ENABLED=false
CORS_ENABLED=true
```

### Configuração do LLM

#### Usando Ollama (Recomendado)
```bash
# 1. Instalar Ollama
curl -fsSL https://ollama.ai/install.sh | sh

# 2. Baixar modelo
ollama pull llama3.2:3b

# 3. Configurar URL no container
-e OLLAMA_BASE_URL=http://host.docker.internal:11434
```

#### Usando Modelo Local
```bash
# 1. Baixar modelo GGUF
wget https://huggingface.co/microsoft/Phi-3-mini-4k-instruct-gguf/resolve/main/Phi-3-mini-4k-instruct-q4.gguf

# 2. Montar volume
-v /path/to/models:/app/gguf

# 3. Configurar path
-e LLM_MODEL_PATH=/app/gguf/Phi-3-mini-4k-instruct-q4.gguf
```

## 📊 **Monitoramento e Métricas**

### Health Checks
```bash
# Status geral do sistema
curl http://localhost:8003/health

# Status específico do LLM
curl http://localhost:8003/health/llm

# Métricas detalhadas
curl http://localhost:8002/metrics
```

### Métricas Disponíveis
- **Performance do LLM**: Tempo de resposta, throughput
- **Geração de NFRs**: Contadores por categoria
- **Casos de Teste**: Distribuição por tipo
- **Qualidade das Stories**: Scores de análise
- **Uso do Sistema**: Requests, errors, latência

## 🔧 **Solução de Problemas**

### Problemas Comuns

#### 1. LLM Não Responde
```bash
# Verificar status
curl http://localhost:8003/health/llm

# Verificar logs
docker logs ado-analyzer

# Soluções:
# - Verificar se Ollama está rodando
# - Confirmar modelo baixado
# - Verificar conectividade de rede
```

#### 2. Erro de Banco de Dados
```bash
# Verificar volume
docker volume inspect ado_data

# Recriar banco
docker exec ado-analyzer python -c "
from app.infrastructure.persistence.database import init_database
import asyncio
asyncio.run(init_database())
"
```

#### 3. Interface Web Não Carrega
```bash
# Verificar se o serviço está rodando
curl http://localhost:8003/health

# Verificar logs de erro
docker logs ado-analyzer | grep ERROR

# Reiniciar container
docker restart ado-analyzer
```

### Logs e Debug

```bash
# Logs em tempo real
docker logs -f ado-analyzer

# Logs específicos por nível
docker logs ado-analyzer 2>&1 | grep ERROR
docker logs ado-analyzer 2>&1 | grep WARNING

# Executar comandos no container
docker exec -it ado-analyzer bash
```

## 🚀 **Deployment em Produção**

### Docker Compose Produção

```yaml
version: '3.8'
services:
  ado-sync-analyzer:
    image: fabiorogeriosj/ado-sync-analyzer:v2
    restart: unless-stopped
    ports:
      - "80:8000"
      - "9090:8001"
    environment:
      - ENVIRONMENT=production
      - DATABASE_URL=postgresql://user:pass@db:5432/ado_sync
      - OLLAMA_BASE_URL=http://ollama:11434
      - ADO_ORGANIZATION=${ADO_ORGANIZATION}
      - ADO_PROJECT=${ADO_PROJECT}
      - ADO_PAT=${ADO_PAT}
    volumes:
      - ado_reports:/app/reports
      - ado_logs:/app/logs
    depends_on:
      - db
      - ollama
    networks:
      - ado_network

  db:
    image: postgres:15
    restart: unless-stopped
    environment:
      - POSTGRES_DB=ado_sync
      - POSTGRES_USER=ado_user
      - POSTGRES_PASSWORD=${DB_PASSWORD}
    volumes:
      - postgres_data:/var/lib/postgresql/data
    networks:
      - ado_network

  ollama:
    image: ollama/ollama:latest
    restart: unless-stopped
    volumes:
      - ollama_data:/root/.ollama
    networks:
      - ado_network

volumes:
  ado_reports:
  ado_logs:
  postgres_data:
  ollama_data:

networks:
  ado_network:
    driver: bridge
```

### Nginx Reverse Proxy

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://localhost:8003;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /metrics {
        proxy_pass http://localhost:8002;
        # Restringir acesso às métricas
        allow 10.0.0.0/8;
        deny all;
    }
}
```

## 📈 **Casos de Uso Avançados**

### Integração CI/CD

```yaml
# .github/workflows/nfr-generation.yml
name: Generate NFRs for New Stories
on:
  push:
    paths: ['stories/**']

jobs:
  generate-nfrs:
    runs-on: ubuntu-latest
    steps:
      - name: Generate NFRs
        run: |
          curl -X POST "${{ secrets.ADO_ANALYZER_URL }}/stories/${{ github.event.story_id }}/nfr" \
            -H "Content-Type: application/json" \
            -d '{"regenerate": true}'
```

### Automação com Scripts

```bash
#!/bin/bash
# bulk-nfr-generation.sh

# Gerar NFRs para todas as stories de um projeto
PROJECT_ID=1
API_URL="http://localhost:8003"

# Obter lista de stories
STORIES=$(curl -s "${API_URL}/stories?project_id=${PROJECT_ID}" | jq -r '.[].id')

for story_id in $STORIES; do
    echo "Generating NFRs for story $story_id..."
    
    curl -X POST "${API_URL}/stories/${story_id}/nfr" \
        -H "Content-Type: application/json" \
        -d '{"regenerate": false}' \
        -s > /dev/null
    
    sleep 2  # Rate limiting
done

echo "NFR generation completed for all stories"
```

## 🎯 **Próximos Passos**

1. **Configurar Sincronização ADO**: Conectar com seu Azure DevOps
2. **Personalizar Categorias NFR**: Adaptar às necessidades do projeto
3. **Configurar Relatórios**: Automatizar geração de relatórios
4. **Integrar CI/CD**: Automatizar análise de novas stories
5. **Monitorar Performance**: Acompanhar métricas de uso

## 📞 **Suporte**

- **Documentação**: `/docs` na interface web
- **Health Check**: `/health` para status do sistema
- **Logs**: `docker logs ado-analyzer` para troubleshooting
- **API Reference**: `/docs` para documentação completa da API

---

**ADO Sync Analyzer V2** - Transformando User Stories em requisitos completos com IA! 🚀