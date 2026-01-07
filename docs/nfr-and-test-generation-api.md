# NFR and Test Case Generation API Documentation

## Overview

O ADO Sync Analyzer V2 agora inclui funcionalidades avançadas para geração automática de:
- **Requisitos Não Funcionais (NFR)** a partir de User Stories
- **Casos de Teste** estruturados para User Stories

Essas funcionalidades utilizam o LLM local integrado para analisar o conteúdo das User Stories e gerar automaticamente requisitos e casos de teste relevantes e estruturados.

## Endpoints Disponíveis

### Geração de Requisitos Não Funcionais

#### POST /stories/{story_id}/nfr
Gera requisitos não funcionais para uma User Story.

**Parâmetros:**
- `story_id` (path): ID da User Story

**Body (opcional):**
```json
{
  "regenerate": false,
  "categories": ["Performance", "Security", "Usability"],
  "priority_filter": "Alta"
}
```

**Resposta:**
```json
{
  "story_id": 123,
  "requirements": [
    {
      "id": 1,
      "story_id": 123,
      "category": "Performance",
      "requirement": "O sistema deve responder em menos de 2 segundos",
      "priority": "Alta",
      "metric": "Tempo de resposta < 2s",
      "generated_at": "2025-11-05T20:00:00Z",
      "model_version": "llama3.2",
      "confidence_score": 0.85
    }
  ],
  "total_count": 6,
  "categories_included": ["Performance", "Security", "Usability"],
  "summary": {
    "total_nfrs": 6,
    "categories": ["Performance", "Security", "Usability"],
    "priority_distribution": {"Alta": 3, "Média": 2, "Baixa": 1}
  }
}
```

#### GET /stories/{story_id}/nfr
Recupera requisitos não funcionais existentes.

**Parâmetros de Query:**
- `categories` (opcional): Lista de categorias para filtrar

### Geração de Casos de Teste

#### POST /stories/{story_id}/test-cases
Gera casos de teste para uma User Story.

**Body (opcional):**
```json
{
  "regenerate": false,
  "test_types": ["Positive", "Negative", "Edge"],
  "priority_filter": "Alta"
}
```

**Resposta:**
```json
{
  "story_id": 123,
  "test_cases": [
    {
      "id": 1,
      "story_id": 123,
      "title": "Teste de login com credenciais válidas",
      "description": "Verificar login com usuário e senha corretos",
      "preconditions": "Usuário cadastrado no sistema",
      "steps": [
        "Acessar página de login",
        "Inserir usuário válido",
        "Inserir senha válida",
        "Clicar em 'Entrar'"
      ],
      "expected_result": "Usuário é redirecionado para dashboard",
      "test_type": "Positive",
      "priority": "Alta",
      "generated_at": "2025-11-05T20:00:00Z",
      "model_version": "llama3.2"
    }
  ],
  "total_count": 8,
  "test_types_included": ["Positive", "Negative", "Edge"],
  "summary": {
    "total_test_cases": 8,
    "type_counts": {"Positive": 4, "Negative": 3, "Edge": 1}
  }
}
```

#### GET /stories/{story_id}/test-cases
Recupera casos de teste existentes.

### Geração Combinada

#### POST /stories/{story_id}/generate-all
Gera tanto NFRs quanto casos de teste em uma única requisição.

**Body (opcional):**
```json
{
  "generate_nfr": true,
  "generate_test_cases": true,
  "regenerate": false,
  "nfr_categories": ["Performance", "Security"],
  "test_case_types": ["Positive", "Negative"]
}
```

### Endpoints de Resumo

#### GET /stories/{story_id}/nfr/summary
Retorna estatísticas resumidas dos NFRs de uma story.

#### GET /stories/{story_id}/test-cases/summary
Retorna estatísticas resumidas dos casos de teste de uma story.

## Categorias de NFR Suportadas

1. **Performance** - Tempo de resposta, throughput, latência
2. **Security** - Autenticação, autorização, proteção de dados
3. **Usability** - Interface, experiência do usuário, acessibilidade
4. **Reliability** - Disponibilidade, recuperação de falhas, estabilidade
5. **Scalability** - Capacidade de crescimento, carga de usuários
6. **Maintainability** - Facilidade de manutenção, monitoramento, logs

## Tipos de Casos de Teste

1. **Positive** - Cenários de sucesso, fluxo principal
2. **Negative** - Validações, tratamento de erros
3. **Edge** - Casos de borda, limites, situações especiais

## Códigos de Erro

### 404 - Not Found
- `STORY_NOT_FOUND`: Story não encontrada
- `NFR_NOT_FOUND`: NFRs não encontrados para a story
- `TEST_CASES_NOT_FOUND`: Casos de teste não encontrados

### 400 - Bad Request
- `INVALID_CATEGORY`: Categoria de NFR inválida
- `INVALID_TEST_TYPE`: Tipo de caso de teste inválido
- `VALIDATION_ERROR`: Erro de validação nos dados de entrada

### 500 - Internal Server Error
- `NFR_GENERATION_FAILED`: Falha na geração de NFRs
- `TEST_CASE_GENERATION_FAILED`: Falha na geração de casos de teste
- `LLM_SERVICE_UNAVAILABLE`: Serviço LLM indisponível

## Métricas e Monitoramento

### Endpoints de Métricas

#### GET /metrics/nfr-generation
Métricas específicas de geração de NFRs.

#### GET /metrics/test-case-generation
Métricas específicas de geração de casos de teste.

### Métricas Coletadas

**NFR Generation:**
- `nfr_generation_requests_total`: Total de requisições de geração
- `nfr_generation_duration_seconds`: Duração da geração
- `nfr_generated_count`: Número de NFRs gerados por story
- `nfr_categories_distribution`: Distribuição por categoria

**Test Case Generation:**
- `test_case_generation_requests_total`: Total de requisições de geração
- `test_case_generation_duration_seconds`: Duração da geração
- `test_cases_generated_count`: Número de casos de teste gerados
- `test_case_types_distribution`: Distribuição por tipo

## Exemplos de Uso

### Exemplo 1: Gerar NFRs para uma Story

```bash
curl -X POST "http://localhost:8003/stories/123/nfr" \
  -H "Content-Type: application/json" \
  -d '{
    "categories": ["Performance", "Security"],
    "regenerate": false
  }'
```

### Exemplo 2: Gerar Casos de Teste

```bash
curl -X POST "http://localhost:8003/stories/123/test-cases" \
  -H "Content-Type: application/json" \
  -d '{
    "test_types": ["Positive", "Negative"],
    "regenerate": false
  }'
```

### Exemplo 3: Geração Combinada

```bash
curl -X POST "http://localhost:8003/stories/123/generate-all" \
  -H "Content-Type: application/json" \
  -d '{
    "generate_nfr": true,
    "generate_test_cases": true,
    "nfr_categories": ["Performance", "Security", "Usability"],
    "test_case_types": ["Positive", "Negative", "Edge"]
  }'
```

### Exemplo 4: Recuperar NFRs Existentes

```bash
curl "http://localhost:8003/stories/123/nfr?categories=Performance,Security"
```

### Exemplo 5: Verificar Métricas

```bash
curl "http://localhost:8003/metrics/nfr-generation"
curl "http://localhost:8003/metrics/test-case-generation"
```

## Configuração e Dependências

### Pré-requisitos
- LLM local configurado e funcionando
- Banco de dados SQLite com migrações aplicadas
- User Stories sincronizadas do Azure DevOps

### Configuração do LLM
As funcionalidades utilizam o mesmo LLM local já configurado no sistema. Certifique-se de que:
- O modelo está carregado e disponível
- O serviço LLM está respondendo aos health checks
- Há recursos suficientes (CPU/memória) para processamento

### Performance
- Geração de NFRs: ~2-5 segundos por story
- Geração de casos de teste: ~3-8 segundos por story
- Geração combinada: ~5-12 segundos por story
- Cache automático: resultados são armazenados no banco

### Fallback
Em caso de falha do LLM, o sistema utiliza templates padrão para gerar:
- NFRs genéricos mas relevantes
- Casos de teste básicos estruturados
- Confiança reduzida (confidence_score = 0.5)

## Integração com Outras Funcionalidades

### Reports
Os NFRs e casos de teste gerados podem ser incluídos nos relatórios do sistema.

### Evolution Tracking
Mudanças nos NFRs e casos de teste são rastreadas quando as stories são atualizadas.

### Quality Analysis
NFRs complementam a análise de qualidade existente, fornecendo requisitos específicos.

## Limitações e Considerações

1. **Qualidade da Input**: A qualidade dos NFRs e casos de teste depende da qualidade da User Story
2. **Contexto**: O LLM pode não ter contexto completo do sistema/domínio
3. **Revisão Manual**: Resultados devem ser revisados por especialistas
4. **Recursos**: Geração consome recursos computacionais significativos
5. **Cache**: Regeneração substitui resultados anteriores

## Troubleshooting

### Problemas Comuns

**Erro: LLM_SERVICE_UNAVAILABLE**
- Verificar se o LLM local está rodando
- Checar logs do serviço LLM
- Verificar recursos disponíveis

**Erro: STORY_NOT_FOUND**
- Confirmar que a story existe no banco
- Verificar se a sincronização foi executada
- Checar permissões de acesso

**Geração Lenta**
- Verificar carga do sistema
- Considerar usar geração assíncrona
- Otimizar recursos do LLM

**Qualidade Baixa dos Resultados**
- Melhorar descrição da User Story
- Adicionar critérios de aceitação detalhados
- Usar regeneração com parâmetros específicos