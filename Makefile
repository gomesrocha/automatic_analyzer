# Makefile for ADO Sync Analyzer V2 Docker Management

.PHONY: help build up down logs clean dev prod test

# Default target
help:
	@echo "ADO Sync Analyzer V2 - Docker Management"
	@echo ""
	@echo "Available targets:"
	@echo "  build      - Build the Docker image"
	@echo "  up         - Start services in development mode"
	@echo "  down       - Stop all services"
	@echo "  logs       - Show logs from all services"
	@echo "  clean      - Clean up containers, networks, and volumes"
	@echo "  dev        - Start development environment"
	@echo "  prod       - Start production environment"
	@echo "  test       - Run tests in container"
	@echo "  shell      - Open shell in running container"
	@echo "  model      - Download and setup LLM model"
	@echo "  backup     - Backup database and data"
	@echo "  restore    - Restore from backup"

# Build the Docker image
build:
	@echo "Building ADO Sync Analyzer V2 Docker image..."
	docker-compose build --no-cache

# Start services in development mode
up:
	@echo "Starting ADO Sync Analyzer V2 in development mode..."
	docker-compose up -d
	@echo "Services started. Access the application at http://localhost:8003"
	@echo "Metrics available at http://localhost:8002"

# Stop all services
down:
	@echo "Stopping all services..."
	docker-compose down

# Show logs from all services
logs:
	docker-compose logs -f

# Clean up everything
clean:
	@echo "Cleaning up containers, networks, and volumes..."
	docker-compose down -v --remove-orphans
	docker system prune -f
	@echo "Cleanup completed."

# Development environment with all services
dev:
	@echo "Starting development environment..."
	docker-compose --profile postgres --profile redis --profile monitoring up -d
	@echo "Development environment started with:"
	@echo "  - Application: http://localhost:8003"
	@echo "  - Metrics: http://localhost:8002"
	@echo "  - PostgreSQL: localhost:5432"
	@echo "  - Redis: localhost:6379"
	@echo "  - Prometheus: http://localhost:9090"
	@echo "  - Grafana: http://localhost:3000 (admin/admin)"

# Production environment
prod:
	@echo "Starting production environment..."
	docker-compose -f docker-compose.yml -f docker-compose.prod.yml --profile postgres --profile redis up -d
	@echo "Production environment started."

# Run tests in container
test:
	@echo "Running tests in container..."
	docker-compose exec ado-sync-analyzer python -m pytest tests/ -v

# Open shell in running container
shell:
	@echo "Opening shell in ADO Sync Analyzer container..."
	docker-compose exec ado-sync-analyzer /bin/bash

# Download and setup LLM model
model:
	@echo "Setting up LLM model..."
	@mkdir -p gguf
	@if [ ! -f "gguf/llama-3.2-1b-instruct-q4_k_m.gguf" ]; then \
		echo "Downloading LLM model (this may take a while)..."; \
		curl -L -o gguf/llama-3.2-1b-instruct-q4_k_m.gguf \
		"https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/resolve/main/Llama-3.2-1B-Instruct-Q4_K_M.gguf"; \
		echo "Model downloaded successfully."; \
	else \
		echo "Model already exists."; \
	fi

# Backup database and data
backup:
	@echo "Creating backup..."
	@mkdir -p backups
	@docker-compose exec postgres pg_dump -U ado_user ado_analyzer > backups/db_backup_$(shell date +%Y%m%d_%H%M%S).sql
	@tar -czf backups/data_backup_$(shell date +%Y%m%d_%H%M%S).tar.gz data/ reports/ logs/
	@echo "Backup completed in backups/ directory."

# Restore from backup
restore:
	@echo "Available backups:"
	@ls -la backups/
	@echo "To restore database: docker-compose exec -T postgres psql -U ado_user ado_analyzer < backups/your_backup.sql"
	@echo "To restore data: tar -xzf backups/your_data_backup.tar.gz"

# Health check
health:
	@echo "Checking service health..."
	@docker-compose ps
	@echo ""
	@echo "Application health:"
	@curl -s http://localhost:8003/health | python -m json.tool || echo "Application not responding"
	@echo ""
	@echo "Metrics health:"
	@curl -s http://localhost:8002/metrics | head -5 || echo "Metrics not available"

# View resource usage
stats:
	@echo "Container resource usage:"
	@docker stats --no-stream

# Update and restart services
update:
	@echo "Updating and restarting services..."
	docker-compose pull
	docker-compose build --no-cache
	docker-compose up -d
	@echo "Services updated and restarted."

# Development setup (first time)
setup:
	@echo "Setting up ADO Sync Analyzer V2 for development..."
	@make model
	@make build
	@make dev
	@echo ""
	@echo "Setup completed! Your development environment is ready."
	@echo "Access the application at http://localhost:8003"