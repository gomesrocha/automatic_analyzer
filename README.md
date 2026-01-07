# ADO Sync Analyzer V2

Sistema multi-tenant para sincronização de Work Items do Azure DevOps com análises automáticas via LLM local, geração de relatórios HTML e acompanhamento da evolução da qualidade.

## ✨ Novidades da V2

- 🧠 **LLM Local**: Integração com llama-cpp-python (sem dependências externas)
- 🏗️ **Hierarquia Features**: Trabalha com Features ao invés de Épicos
- 📄 **Relatórios HTML**: Geração de relatórios ricos com visualizações
- 📈 **Evolução da Qualidade**: Acompanhamento temporal das análises
- ⚡ **Performance Melhorada**: Otimizações e monitoramento aprimorado

## Funcionalidades

- 🔄 Sincronização incremental de Work Items do Azure DevOps
- 🤖 Análises automáticas de qualidade via **LLM local** (llama-3.2-1b)
- 📊 **Relatórios HTML** com gráficos e métricas de qualidade
- 📈 **Rastreamento de evolução** da qualidade ao longo do tempo
- 🏢 Multi-tenant com isolamento por cliente
- 🏗️ Hierarquia **Client → Project → Feature → User Story**
- 📊 APIs REST para cadastro, consulta e operações
- 📈 Métricas Prometheus e observabilidade aprimorada
- 🔒 Segurança com criptografia de PATs e CORS configurável
- ⚡ Processamento assíncrono e resiliente
- 🐳 Containerização com Docker

## Arquitetura

O sistema segue princípios de Domain-Driven Design (DDD) com separação em camadas:

- **Domain**: Entidades, objetos de valor e regras de negócio
- **Application**: Casos de uso e orquestração
- **Infrastructure**: Integrações externas (ADO, Ollama, DB)
- **Interface**: APIs REST (FastAPI)

### Bounded Contexts

- **Ingestion Context**: Integração com Azure DevOps (Features + User Stories)
- **Analysis Context**: Análises via LLM local (llama-cpp-python)
- **Catalog Context**: Modelos de domínio (Feature-based hierarchy)
- **Evolution Context**: Rastreamento temporal da qualidade
- **Reporting Context**: Geração de relatórios HTML/PDF
- **Orchestration Context**: Casos de uso e políticas

## Requisitos

- Python 3.11+
- uv (gerenciador de dependências)
- SQLite (desenvolvimento) ou PostgreSQL (produção)
- **Modelo LLM local** (llama-3.2-1b-instruct-q4_k_m.gguf - 770MB)
- Azure DevOps (PAT necessário)
- **Recursos mínimos**: 4GB RAM, 2GB storage

## Instalação Rápida

### Usando Docker (Recomendado)

```bash
# Clone o repositório
git clone <repository-url>
cd ado-sync-analyzer-v2

# Baixe o modelo LLM (770MB)
mkdir -p gguf
wget -O gguf/llama-3.2-1b-instruct-q4_k_m.gguf \
  "https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/resolve/main/Llama-3.2-1B-Instruct-Q4_K_M.gguf"

# Configure o ambiente
cp .env.example .env
# Edite .env com suas configurações

# Inicie com Docker Compose
docker-compose up -d

# Verifique se está funcionando
curl http://localhost:8000/health
curl http://localhost:8000/health/llm
```

### Desenvolvimento Local

```bash
# Clone o repositório
git clone <repository-url>
cd ado-sync-analyzer

# Instale uv se não tiver
pip install uv

# Execute o script de desenvolvimento
./scripts/run-dev.sh
```

## Configuração

### Variáveis de Ambiente

Copie `.env.example` para `.env` e configure:

```bash
# Ambiente
ENVIRONMENT=dev  # dev, test, prod

# Database
DATABASE_URL=sqlite:///./data/ado_analyzer.db

# LLM Local (V2)
LLM_MODEL_PATH=./gguf/llama-3.2-1b-instruct-q4_k_m.gguf
LLM_CONTEXT_SIZE=4096
LLM_THREADS=4
LLM_TEMPERATURE=0.0

# Relatórios (V2)
REPORT_OUTPUT_DIR=./reports
REPORT_CACHE_TTL=3600
REPORT_MAX_STORIES=1000

# Evolução (V2)
EVOLUTION_COMPARISON_DAYS=30
EVOLUTION_CHANGE_THRESHOLD=0.5

# Segurança
SECRET_KEY=your-secret-key-here
ALLOW_ORIGINS=["*"]  # Para desenvolvimento

# Sync
COLLECT_INTERVAL_MINUTES=1440
SYNC_BATCH_SIZE=200

# Logs
LOG_LEVEL=INFO
```

### Configuração de Produção

Para produção, use PostgreSQL e configure adequadamente:

```bash
ENVIRONMENT=prod
DATABASE_URL=postgresql://user:password@localhost/ado_analyzer
LLM_MODEL_PATH=/app/gguf/llama-3.2-1b-instruct-q4_k_m.gguf
LLM_THREADS=8  # Use mais threads em produção
REPORT_OUTPUT_DIR=/app/reports
SECRET_KEY=your-very-secure-secret-key-32-chars-min
ALLOW_ORIGINS=["https://your-domain.com"]
LOG_LEVEL=WARNING
```

## Uso

### 1. Cadastrar Cliente

```bash
curl -X POST http://localhost:8000/clients \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Minha Empresa",
    "organization": "minha-org",
    "pat": "seu-personal-access-token"
  }'
```

### 2. Sincronizar Dados

```bash
# Sincronização manual
curl -X POST http://localhost:8000/sync/clients/{client_id}

# Reanálise de stories
curl -X POST http://localhost:8000/clients/{client_id}/reanalyze-stories
```

### 3. Gerar Relatórios (V2)

```bash
# Gerar relatório HTML de projeto
curl -X POST http://localhost:8000/api/reports/projects/{project_id}/generate

# Baixar relatório gerado
curl http://localhost:8000/api/reports/projects/{project_id}/html

# Listar relatórios disponíveis
curl http://localhost:8000/api/reports/projects/{project_id}
```

### 4. Consultar Dados

```bash
# Listar projetos
curl "http://localhost:8000/projects?client_id={client_id}"

# Listar features (V2)
curl "http://localhost:8000/features?project_id={project_id}"

# Listar stories com análises
curl "http://localhost:8000/stories?project_id={project_id}"

# Ver análises de uma story
curl "http://localhost:8000/analyses?story_id={story_id}"

# Ver evolução da qualidade (V2)
curl "http://localhost:8000/api/evolution/projects/{project_id}"
curl "http://localhost:8000/api/evolution/stories/{story_id}/timeline"
```

## API Endpoints

### Clientes
- `POST /clients` - Cadastrar cliente
- `GET /clients` - Listar clientes
- `GET /clients/{id}` - Obter cliente
- `PUT /clients/{id}` - Atualizar cliente
- `DELETE /clients/{id}` - Remover cliente

### Sincronização
- `POST /sync/clients/{client_id}` - Sincronizar cliente
- `POST /sync/all` - Sincronizar todos os clientes
- `POST /clients/{client_id}/reanalyze-stories` - Reanalisar stories

### Consultas
- `GET /projects?client_id=` - Listar projetos
- `GET /features?project_id=` - Listar features (V2)
- `GET /epics?project_id=` - Listar épicos (DEPRECATED: use /features)
- `GET /stories?project_id=` - Listar stories
- `GET /stories/by-feature?feature_id=` - Stories por feature (V2)
- `GET /stories/by-epic?epic_id=` - Stories por épico (DEPRECATED: use /stories/by-feature)
- `GET /stories/all?client_id=` - Todas as stories do cliente
- `GET /analyses?story_id=` - Listar análises

### Relatórios (V2)
- `POST /api/reports/projects/{id}/generate` - Gerar relatório
- `GET /api/reports/projects/{id}/html` - Baixar relatório HTML
- `GET /api/reports/projects/{id}` - Listar relatórios

### Evolução da Qualidade (V2)
- `GET /api/evolution/projects/{id}` - Métricas de evolução do projeto
- `GET /api/evolution/stories/{id}/timeline` - Timeline de evolução da story

### Monitoramento
- `GET /health` - Health check geral (V2)
- `GET /health/llm` - Health check do LLM local (V2)
- `GET /health/database` - Health check do banco (V2)
- `GET /healthz` - Health check (liveness)
- `GET /readyz` - Readiness check
- `GET /metrics` - Métricas Prometheus (porta 8001)
- `GET /version` - Informações de versão

## Desenvolvimento

### Estrutura do Projeto

```
app/
├── api/                 # Rotas FastAPI
├── application/         # Casos de uso
│   ├── evolution_tracker.py      # Rastreamento de evolução (V2)
│   ├── report_generator.py       # Geração de relatórios (V2)
│   └── quality_evolution_monitor.py  # Monitor de qualidade (V2)
├── domain/             # Entidades e regras de negócio
├── infrastructure/     # Integrações externas
│   ├── ado/           # Cliente Azure DevOps
│   ├── analysis/      # LLM local (llama-cpp-python) (V2)
│   ├── observability/ # Logs, métricas, tracing
│   ├── persistence/   # Repositórios e DB
│   ├── resilience/    # Retry e circuit breaker
│   └── security/      # Criptografia e middleware
├── settings/          # Configurações
├── templates/         # Templates HTML para relatórios (V2)
├── docs/             # Documentação (V2)
├── gguf/             # Modelos LLM (V2)
└── reports/          # Relatórios gerados (V2)
```

### Comandos de Desenvolvimento

```bash
# Instalar dependências
uv sync

# Executar aplicação
./scripts/run-dev.sh

# Executar testes (quando implementados)
uv run pytest

# Linting e formatação
uv run ruff check .
uv run ruff format .

# Verificação de tipos
uv run mypy app/

# Análise de segurança
uv run bandit -r app/
```

### Docker

```bash
# Build da imagem
./scripts/build-docker.sh

# Executar com Docker Compose
docker-compose up -d

# Logs
docker-compose logs -f ado-sync-analyzer

# Parar
docker-compose down
```

## Monitoramento

### Métricas Prometheus

O sistema expõe métricas em `/metrics` (porta 8001):

**Métricas Existentes:**
- `sync_requests_total` - Total de requisições de sync
- `stories_processed_total` - Stories processadas
- `analysis_requests_total` - Requisições de análise
- `ado_http_requests_total` - Requisições para ADO
- `failures_total` - Total de falhas

**Novas Métricas V2:**
- `llm_model_loading_duration_seconds` - Tempo de carregamento do modelo
- `llm_inference_duration_seconds` - Tempo de inferência por análise
- `llm_model_memory_usage_bytes` - Uso de memória do modelo
- `llm_inference_tokens` - Tokens gerados por análise
- `report_generation_duration_seconds` - Tempo de geração de relatórios
- `quality_evolution_changes_total` - Mudanças na qualidade rastreadas

### Logs Estruturados

Logs em formato JSON com campos:
- `timestamp`, `level`, `message`
- `trace_id`, `client_id`, `project_id`
- `subsystem`, `operation`

### Health Checks

- `/health` - Health check geral com status detalhado (V2)
- `/health/llm` - Verifica status do LLM local (V2)
- `/health/database` - Verifica conexão com banco (V2)
- `/healthz` - Verifica se o serviço está rodando
- `/readyz` - Verifica dependências (DB, LLM)

## Segurança

- PATs criptografados em repouso
- Mascaramento de dados sensíveis em logs
- CORS configurável por ambiente
- Rate limiting em produção
- Headers de segurança
- Validação de entrada

## Performance

- Processamento em lotes (batch size configurável)
- Retry com backoff exponencial
- Circuit breaker para serviços externos
- Cache de análises baseado em content hash
- Conexões de banco otimizadas

## Troubleshooting

### Problemas Comuns

1. **LLM não carrega (V2)**
   ```bash
   # Verificar se o modelo existe
   ls -la gguf/llama-3.2-1b-instruct-q4_k_m.gguf
   
   # Verificar memória disponível (mínimo 2GB)
   free -h
   
   # Testar carregamento do modelo
   curl http://localhost:8000/health/llm
   ```

2. **Erro de PAT do Azure DevOps**
   - Verificar se PAT tem permissões de leitura para Work Items
   - Verificar se organização está correta

3. **Banco de dados não inicializa**
   - Verificar permissões de escrita no diretório
   - Para PostgreSQL, verificar string de conexão

4. **Relatórios não geram (V2)**
   ```bash
   # Verificar diretório de relatórios
   ls -la reports/
   
   # Verificar templates
   ls -la templates/reports/
   
   # Testar geração
   curl -X POST http://localhost:8000/api/reports/projects/1/generate
   ```

### Logs de Debug

```bash
# Ativar logs de debug
export LOG_LEVEL=DEBUG

# Ver logs específicos
docker-compose logs -f ado-sync-analyzer | grep "ERROR\|WARNING"
```

## Migração da V1 para V2

### Principais Mudanças

- **LLM Local**: Substitui Ollama por llama-cpp-python
- **Features**: Hierarquia agora usa Features ao invés de Épicos
- **Relatórios**: Novos endpoints para geração de relatórios HTML
- **Evolução**: Rastreamento temporal da qualidade das análises

### Guia de Migração

```bash
# 1. Backup dos dados V1
cp data/ado_analyzer.db data/ado_analyzer_v1.backup

# 2. Baixar modelo LLM
mkdir -p gguf
wget -O gguf/llama-3.2-1b-instruct-q4_k_m.gguf \
  "https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/resolve/main/Llama-3.2-1B-Instruct-Q4_K_M.gguf"

# 3. Atualizar configuração
cp .env .env.v1.backup
# Adicionar configurações V2 no .env

# 4. Executar migração
docker-compose up -d
docker-compose exec ado-sync-analyzer python scripts/migrate.py --from-v1

# 5. Validar migração
curl http://localhost:8000/health
curl http://localhost:8000/health/llm
```

### Documentação Detalhada

- 📖 **[Guia de Deployment](docs/deployment-guide-v2.md)** - Instruções completas de deployment
- 🧠 **[Setup do LLM](docs/llm-setup-guide.md)** - Configuração detalhada do LLM local
- 🔄 **[Guia de Migração](docs/migration-guide-v2.md)** - Migração detalhada da V1 para V2
- 🚨 **[Troubleshooting](docs/troubleshooting-guide.md)** - Solução de problemas
- 📊 **[API V2](docs/api-documentation-v2.md)** - Documentação da API V2

## Contribuição

1. Fork o projeto
2. Crie uma branch para sua feature
3. Commit suas mudanças
4. Push para a branch
5. Abra um Pull Request

## Licença

MIT License