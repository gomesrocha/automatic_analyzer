# ADO Sync Analyzer V2 - Visão Geral Completa do Sistema

## 🎯 Visão Geral

O ADO Sync Analyzer V2 é uma plataforma completa de análise e geração automática para User Stories do Azure DevOps, com capacidades avançadas de IA local para:

- **Sincronização** de dados do Azure DevOps
- **Análise de qualidade** automática de User Stories
- **Geração de Requisitos Não Funcionais (NFR)**
- **Geração de Casos de Teste** estruturados
- **Relatórios** detalhados e personalizáveis
- **Monitoramento** e métricas em tempo real

## 🏗️ Arquitetura do Sistema

### Componentes Principais

```
┌─────────────────────────────────────────────────────────────────┐
│                        ADO Sync Analyzer V2                     │
├─────────────────────────────────────────────────────────────────┤
│  🌐 API Layer (FastAPI)                                        │
│  ├── Health & Metrics    ├── Stories & Features                │
│  ├── Reports & Evolution ├── NFR & Test Generation             │
│  └── Sync & Clients      └── Authentication                    │
├─────────────────────────────────────────────────────────────────┤
│  🧠 Application Layer                                          │
│  ├── Analysis Engine     ├── Report Generator                 │
│  ├── NFR Generator       ├── Test Case Generator              │
│  ├── Evolution Tracker   └── Sync Orchestrator               │
├─────────────────────────────────────────────────────────────────┤
│  🔧 Infrastructure Layer                                       │
│  ├── Local LLM Engine    ├── SQLite Database                  │
│  ├── Metrics & Monitoring├── Security & Validation            │
│  └── Cache & Resilience  └── Background Tasks                 │
├─────────────────────────────────────────────────────────────────┤
│  🗄️ Data Layer                                                │
│  ├── Stories & Features  ├── Analysis & Reports               │
│  ├── NFRs & Test Cases   └── Clients & Projects               │
└─────────────────────────────────────────────────────────────────┘
```

## 🚀 Funcionalidades Principais

### 1. **Sincronização Azure DevOps**
- Conexão segura com múltiplas organizações
- Sincronização incremental de Work Items
- Suporte a diferentes tipos de item (User Story, Feature, Epic)
- Detecção automática de mudanças

### 2. **Análise de Qualidade com IA**
- Análise automática usando LLM local
- Scores de qualidade (1-5) para múltiplas dimensões
- Rastreamento de evolução temporal
- Sugestões de melhoria

### 3. **Geração de NFRs (Novo!)**
- Requisitos não funcionais automáticos
- 6 categorias: Performance, Security, Usability, Reliability, Scalability, Maintainability
- Métricas quantificáveis quando possível
- Fallback inteligente

### 4. **Geração de Casos de Teste (Novo!)**
- Casos de teste estruturados
- 3 tipos: Positivo, Negativo, Casos de Borda
- Passos detalhados e resultados esperados
- Cobertura abrangente de cenários

### 5. **Relatórios Avançados**
- Relatórios HTML interativos
- Filtros personalizáveis
- Exportação em múltiplos formatos
- Geração assíncrona para projetos grandes

### 6. **Monitoramento e Métricas**
- Métricas Prometheus integradas
- Health checks abrangentes
- Performance monitoring do LLM
- Alertas automáticos

## 📊 Endpoints da API

### Core Endpoints
```
GET  /health                    # Status geral do sistema
GET  /health/llm               # Status do LLM local
GET  /metrics/summary          # Resumo de métricas
```

### Projetos e Features
```
GET  /projects                 # Lista projetos
GET  /features                 # Lista features
GET  /features/{id}            # Detalhes de feature
GET  /features/{id}/stories    # Stories de uma feature
GET  /features/{id}/metrics    # Métricas de feature
```

### Stories e Análises
```
GET  /stories                  # Lista stories
GET  /stories/{id}             # Detalhes de story
GET  /stories/by-feature       # Stories por feature
GET  /analyses                 # Lista análises
```

### NFR Generation (Novo!)
```
POST /stories/{id}/nfr         # Gera NFRs
GET  /stories/{id}/nfr         # Recupera NFRs
GET  /stories/{id}/nfr/summary # Estatísticas NFRs
```

### Test Case Generation (Novo!)
```
POST /stories/{id}/test-cases         # Gera casos de teste
GET  /stories/{id}/test-cases         # Recupera casos
GET  /stories/{id}/test-cases/summary # Estatísticas
POST /stories/{id}/generate-all       # Gera NFRs + Casos
```

### Relatórios
```
GET  /reports/projects/{id}           # Lista relatórios
POST /reports/projects/{id}/generate  # Gera relatório
GET  /reports/projects/{id}/html      # Relatório HTML
GET  /reports/projects/{id}/reports/{id}/download # Download
```

### Métricas Específicas (Novo!)
```
GET  /metrics/nfr-generation         # Métricas NFR
GET  /metrics/test-case-generation   # Métricas Test Cases
```

## 🗄️ Modelo de Dados

### Entidades Principais

#### Stories
```sql
stories (
  id, project_id, feature_id, ado_id,
  title, description, acceptance_criteria,
  state, work_item_type, content_hash,
  created_at, updated_at
)
```

#### NFRs (Novo!)
```sql
non_functional_requirements (
  id, story_id, category, requirement,
  priority, metric, confidence_score,
  generated_at, model_version
)
```

#### Test Cases (Novo!)
```sql
test_cases (
  id, story_id, title, description,
  preconditions, steps, expected_result,
  test_type, priority, generated_at
)
```

#### Análises
```sql
analyses (
  id, story_id, model_name, overall_score,
  smart_json, feasibility, testability,
  created_at, input_hash
)
```

## 🔧 Configuração e Deploy

### Variáveis de Ambiente Essenciais

```bash
# Ambiente
ENVIRONMENT=production
API_VERSION=v2
LOG_LEVEL=INFO

# Banco de Dados
DATABASE_URL=sqlite:///app/data/ado_analyzer.db

# LLM Local
LLM_MODEL_PATH=/app/gguf/model.gguf
LLM_CONTEXT_SIZE=4096
LLM_MAX_TOKENS=2048

# Azure DevOps (por cliente)
ADO_ORGANIZATION=your-org
ADO_PAT=your-personal-access-token

# Segurança
SECRET_KEY=your-secret-key
ENCRYPTION_KEY=your-encryption-key

# Performance
WORKERS=4
MAX_CONNECTIONS=100
CACHE_TTL=3600

# Métricas
METRICS_ENABLED=true
METRICS_PORT=8001
TRACING_ENABLED=true
```

### Docker Configuration

#### Dockerfile Otimizado
```dockerfile
FROM python:3.11-slim as builder

# Instalar dependências de build
RUN apt-get update && apt-get install -y \
    build-essential \
    cmake \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Instalar uv para gerenciamento de dependências
RUN pip install uv

WORKDIR /app
COPY pyproject.toml uv.lock* ./
COPY README.md ./

# Instalar dependências Python
RUN if [ -f "uv.lock" ]; then \
        uv sync --frozen --no-dev; \
    else \
        uv sync --no-dev; \
    fi

# Imagem de produção
FROM python:3.11-slim as production

# Instalar dependências de runtime
RUN apt-get update && apt-get install -y \
    curl \
    libgomp1 \
    libopenblas0 \
    && rm -rf /var/lib/apt/lists/*

# Criar usuário não-root
RUN groupadd -r -g 1000 appuser && \
    useradd -r -u 1000 -g appuser appuser

WORKDIR /app

# Copiar ambiente virtual
COPY --from=builder /app/.venv /app/.venv

# Copiar código da aplicação
COPY app/ ./app/
COPY templates/ ./templates/
COPY scripts/ ./scripts/
COPY docker-entrypoint.sh ./
COPY README.md ./

# Criar diretórios necessários
RUN mkdir -p \
    /app/data \
    /app/logs \
    /app/gguf \
    /app/reports \
    /app/docs \
    && chown -R appuser:appuser /app

# Configurar entrypoint
RUN chmod +x docker-entrypoint.sh

# Documentação sobre modelos GGUF
RUN echo "# GGUF models should be mounted as volumes or copied during deployment" > /app/gguf/README.md

USER appuser

# Variáveis de ambiente
ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONPATH="/app"
ENV PYTHONUNBUFFERED=1

EXPOSE 8000 8001

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

ENTRYPOINT ["./docker-entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

#### Docker Compose para Produção
```yaml
version: '3.8'

services:
  ado-sync-analyzer:
    build: .
    ports:
      - "8000:8000"  # API
      - "8001:8001"  # Métricas
    environment:
      - ENVIRONMENT=production
      - DATABASE_URL=sqlite:///app/data/ado_analyzer.db
      - LLM_MODEL_PATH=/app/gguf/model.gguf
      - METRICS_ENABLED=true
    volumes:
      - ./data:/app/data
      - ./gguf:/app/gguf
      - ./logs:/app/logs
      - ./reports:/app/reports
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 60s

  prometheus:
    image: prom/prometheus:latest
    ports:
      - "9090:9090"
    volumes:
      - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--storage.tsdb.path=/prometheus'
    restart: unless-stopped

  grafana:
    image: grafana/grafana:latest
    ports:
      - "3000:3000"
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=admin
    volumes:
      - grafana-storage:/var/lib/grafana
    restart: unless-stopped

volumes:
  grafana-storage:
```

## 🧪 Testes e Qualidade

### Estrutura de Testes
```
tests/
├── unit/                    # Testes unitários
│   ├── test_nfr_generator.py
│   ├── test_test_case_generator.py
│   ├── test_analysis_engine.py
│   └── test_repositories.py
├── integration/             # Testes de integração
│   ├── test_api_endpoints.py
│   ├── test_llm_integration.py
│   └── test_database.py
├── e2e/                     # Testes end-to-end
│   ├── test_full_workflow.py
│   └── test_report_generation.py
└── fixtures/                # Dados de teste
    ├── sample_stories.json
    └── sample_responses.json
```

### Comandos de Teste
```bash
# Testes unitários
pytest tests/unit/ -v

# Testes de integração
pytest tests/integration/ -v

# Testes completos com cobertura
pytest --cov=app --cov-report=html

# Testes de performance
pytest tests/performance/ --benchmark-only
```

## 📈 Monitoramento e Observabilidade

### Métricas Coletadas

#### Core Metrics
- `sync_requests_total`: Requisições de sincronização
- `stories_processed_total`: Stories processadas
- `analysis_requests_total`: Análises realizadas

#### NFR Metrics (Novo!)
- `nfr_generation_requests_total`: Gerações de NFR
- `nfr_generation_duration_seconds`: Duração da geração
- `nfr_generated_count`: Quantidade de NFRs gerados
- `nfr_categories_distribution`: Distribuição por categoria

#### Test Case Metrics (Novo!)
- `test_case_generation_requests_total`: Gerações de casos
- `test_case_generation_duration_seconds`: Duração
- `test_cases_generated_count`: Quantidade gerada
- `test_case_types_distribution`: Distribuição por tipo

#### LLM Metrics
- `llm_requests_total`: Requisições ao LLM
- `llm_request_duration_seconds`: Duração das requisições
- `llm_model_load_time_seconds`: Tempo de carregamento

### Dashboards Grafana

#### Dashboard Principal
- Status geral do sistema
- Throughput de requisições
- Latência média
- Taxa de erro

#### Dashboard NFR & Test Cases
- Gerações por hora/dia
- Distribuição por categoria/tipo
- Performance do LLM
- Taxa de sucesso

## 🔒 Segurança

### Medidas Implementadas
- Validação de entrada robusta
- Sanitização de dados
- Criptografia de tokens
- Rate limiting
- Logs de auditoria
- Validação de configuração

### Boas Práticas
- Princípio do menor privilégio
- Rotação regular de tokens
- Monitoramento de anomalias
- Backup regular de dados
- Atualizações de segurança

## 🚀 Deploy para Produção

### Kubernetes Deployment
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ado-sync-analyzer
spec:
  replicas: 3
  selector:
    matchLabels:
      app: ado-sync-analyzer
  template:
    metadata:
      labels:
        app: ado-sync-analyzer
    spec:
      containers:
      - name: ado-sync-analyzer
        image: your-registry/ado-sync-analyzer:v2
        ports:
        - containerPort: 8000
        - containerPort: 8001
        env:
        - name: ENVIRONMENT
          value: "production"
        - name: DATABASE_URL
          valueFrom:
            secretKeyRef:
              name: ado-secrets
              key: database-url
        resources:
          requests:
            memory: "2Gi"
            cpu: "1000m"
          limits:
            memory: "4Gi"
            cpu: "2000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 60
          periodSeconds: 30
        readinessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
```

## 📋 Roadmap

### Próximas Funcionalidades
- [ ] Interface Web React
- [ ] Integração com Slack/Teams
- [ ] Templates personalizáveis
- [ ] API GraphQL
- [ ] Machine Learning para predições
- [ ] Integração com Jira
- [ ] Relatórios em PDF
- [ ] Dashboard executivo

### Melhorias Técnicas
- [ ] Cache Redis distribuído
- [ ] Processamento assíncrono
- [ ] Sharding de banco
- [ ] CDN para relatórios
- [ ] Backup automático
- [ ] Disaster recovery

## 🆘 Troubleshooting

### Problemas Comuns

#### LLM não carrega
```bash
# Verificar modelo
ls -la /app/gguf/
curl http://localhost:8000/health/llm
```

#### Banco de dados corrompido
```bash
# Backup e restauração
cp /app/data/ado_analyzer.db /app/data/backup.db
python scripts/migrate.py --reset
```

#### Performance lenta
```bash
# Verificar métricas
curl http://localhost:8001/metrics
# Verificar recursos
docker stats
```

## 📞 Suporte

### Logs Importantes
- `/app/logs/app.log`: Logs da aplicação
- `/app/logs/llm.log`: Logs do LLM
- `/app/logs/sync.log`: Logs de sincronização

### Comandos Úteis
```bash
# Status completo
curl http://localhost:8000/health

# Métricas resumidas
curl http://localhost:8000/metrics/summary

# Validação de configuração
python -m app.infrastructure.validation.config_validator
```

---

**ADO Sync Analyzer V2** - Transformando User Stories em insights acionáveis com IA! 🚀