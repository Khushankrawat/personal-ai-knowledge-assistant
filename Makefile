.PHONY: help dev test db-reset migrate build up down logs clean install

# Default target
help:
	@echo "Available targets:"
	@echo "  dev         - Start development environment"
	@echo "  test        - Run tests"
	@echo "  db-reset    - Reset database"
	@echo "  migrate     - Run database migrations"
	@echo "  build       - Build all services"
	@echo "  up          - Start all services"
	@echo "  down        - Stop all services"
	@echo "  logs        - Show logs"
	@echo "  clean       - Clean up containers and volumes"
	@echo "  install     - Install dependencies"

# Development
dev:
	@echo "Starting development environment..."
	@echo "Starting API server..."
	cd apps/api && python3 main-demo.py &
	@echo "Starting web application..."
	cd apps/web && npm run dev &
	@echo "Services starting..."
	@echo "API: http://localhost:8081"
	@echo "Web: http://localhost:3000"

# Testing
test:
	@echo "Running tests..."
	cd apps/api && python3 -m pytest tests/ -v
	cd apps/web && npm test

# Database operations (for future use with local PostgreSQL)
db-reset:
	@echo "Database reset not available without Docker"
	@echo "To use a real database, install PostgreSQL locally"

migrate:
	@echo "Migrations not available without database"
	@echo "To use migrations, install PostgreSQL locally"

# Service operations
up:
	@echo "Starting all services..."
	@echo "Starting API server..."
	cd apps/api && python3 main-demo.py &
	@echo "Starting web application..."
	cd apps/web && npm run dev &
	@echo "Services started!"
	@echo "API: http://localhost:8081"
	@echo "Web: http://localhost:3000"

down:
	@echo "Stopping all services..."
	pkill -f "python3 main-demo.py" || true
	pkill -f "next dev" || true
	@echo "Services stopped"

logs:
	@echo "Showing logs..."
	@echo "Use 'ps aux | grep -E \"(python|node)\"' to see running processes"

clean:
	@echo "Cleaning up..."
	pkill -f "python3 main-demo.py" || true
	pkill -f "next dev" || true
	@echo "Cleanup complete"

# Installation
install:
	@echo "Installing dependencies..."
	cd apps/api && pip install -r requirements.txt
	cd apps/web && npm install

# Quick start
start: install up migrate
	@echo "System ready! Visit http://localhost:3000"
