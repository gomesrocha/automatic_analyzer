# 🚀 Guia de Deploy - Atualizações INVEST

## 📋 Scripts Disponíveis

### 🎯 Script Unificado (Recomendado)
```bash
# Detecta automaticamente Docker/Podman e executa deploy
./scripts/deploy-invest.sh [tag]
```

### 🐳 Docker Local
```bash
# Para desenvolvimento local com Docker
./scripts/restart-docker.sh [tag]
```

### 🐙 Podman Servidor
```bash
# Para servidor com Podman
./scripts/restart-podman.sh [tag]
```

## 🔧 Pré-requisitos

### Geral
- `curl` instalado (para health checks)
- Arquivo `.env` configurado (será criado automaticamente se não existir)

### Para Docker
- Docker instalado e rodando
- Usuário com permissões Docker

### Para Podman
- Podman instalado
- SELinux configurado (se aplicável)

## 📁 Estrutura de Volumes

Os scripts criam automaticamente os seguintes volumes:

```
projeto/
├── data/          # Dados da aplicação
├── reports/       # Relatórios gerados
├── models/        # Modelos LLM
└── .env          # Configurações
```

## ⚙️ Configuração do .env

### Variáveis Essenciais
```bash
# Database
DATABASE_URL=sqlite:///app/data/ado_analyzer.db

# LLM
LLM_MODEL_PATH=/app/models/your-model.gguf

# Azure DevOps (opcional)
ADO_PAT=your_personal_access_token
ADO_ORGANIZATION=your-org
```

### Variáveis INVEST
```bash
# INVEST Configuration
INVEST_ANALYSIS_ENABLED=true
INVEST_SCORE_THRESHOLD=3.0
INVEST_REQUIRE_ACCEPTANCE_CRITERIA=true
```

## 🚀 Processo de Deploy

### 1. Preparação
```bash
# Tornar scripts executáveis
chmod +x scripts/*.sh

# Verificar configuração
cp .env.v2.example .env
# Editar .env com suas configurações
```

### 2. Deploy
```bash
# Opção 1: Script automático (recomendado)
./scripts/deploy-invest.sh

# Opção 2: Docker específico
./scripts/restart-docker.sh invest-v2.1

# Opção 3: Podman específico  
./scripts/restart-podman.sh invest-v2.1
```

### 3. Verificação
```bash
# Health check geral
curl http://localhost:8000/health

# Health check INVEST
curl http://localhost:8000/health/invest

# Health check Sync
curl http://localhost:8000/health/sync

# Interface web
open http://localhost:8000/web/dashboard
```

## 🔍 Troubleshooting

### Container não inicia
```bash
# Ver logs
docker logs ado-analyzer-container
# ou
podman logs ado-analyzer-container

# Verificar configuração
cat .env
```

### Health check falha
```bash
# Verificar se porta está livre
netstat -tlnp | grep :8000

# Testar conectividade
curl -v http://localhost:8000/health
```

### Problemas de volume (Podman)
```bash
# Verificar SELinux
ls -Z data/
# Se necessário, ajustar contexto
sudo setsebool -P container_manage_cgroup true
```

## 📊 Funcionalidades Ativas Pós-Deploy

### ✅ INVEST Analysis
- Análise completa com critérios I-N-V-E-S-T
- Score de 1-5 para cada critério
- Validação automática de acceptance criteria
- Penalização para stories sem critérios

### ✅ Interface Atualizada
- Templates priorizando INVEST
- Fallback gracioso para dados legados
- Botões de upgrade para análises antigas
- Educação sobre critérios INVEST

### ✅ APIs Melhoradas
- Endpoints com dados INVEST prioritários
- Compatibilidade com dados legados
- Health checks específicos
- Monitoramento de performance

### ✅ Sync Incremental
- Detecção automática de mudanças
- Sincronização otimizada
- Monitoramento de performance
- Recuperação automática de erros

## 🎯 Próximos Passos

### Após Deploy Bem-sucedido
1. **Testar Funcionalidades**:
   - Criar/analisar user stories
   - Verificar scores INVEST
   - Testar geração de NFRs/testes

2. **Migrar Dados Legados**:
   - Usar botão "Upgrade to INVEST" nas análises
   - Executar migração em lote via dashboard
   - Verificar consistência dos dados

3. **Configurar Monitoramento**:
   - Configurar alertas de health check
   - Monitorar performance INVEST
   - Acompanhar adoção pelos usuários

## 📞 Suporte

### Logs Importantes
```bash
# Logs da aplicação
docker/podman logs ado-analyzer-container

# Health checks
curl http://localhost:8000/health/detailed
```

### Comandos Úteis
```bash
# Restart rápido
docker/podman restart ado-analyzer-container

# Rebuild completo
./scripts/deploy-invest.sh

# Cleanup completo
docker/podman rm -f ado-analyzer-container
docker/podman rmi ado-sync-analyzer:invest-v2.1
```