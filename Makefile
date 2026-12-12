.PHONY: help install run test clean docker-build docker-up docker-down

help:
	@echo "ARGUS Deployer - Makefile"
	@echo ""
	@echo "Commands:"
	@echo "  make install      - Install Python dependencies"
	@echo "  make run          - Run deployer locally"
	@echo "  make test         - Run tests"
	@echo "  make docker-build - Build Docker image"
	@echo "  make docker-up    - Start deployer in Docker"
	@echo "  make docker-down  - Stop deployer in Docker"
	@echo "  make clean        - Clean build artifacts"

install:
	python3 -m venv venv
	./venv/bin/pip install -r requirements.txt

run:
	python3 deployer/app.py

test:
	python3 -m pytest tests/ -v

docker-build:
	docker-compose build

docker-up:
	docker-compose up -d
	@echo "Deployer running on http://localhost:4000"

docker-down:
	docker-compose down

docker-logs:
	docker-compose logs -f

clean:
	rm -rf __pycache__ .pytest_cache venv build dist *.egg-info
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
