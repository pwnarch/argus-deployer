FROM python:3.11-slim

WORKDIR /app

# Install Docker CLI + Compose plugin (needed to orchestrate benchmark containers
# via the mounted host docker.sock) and curl (for healthchecks)
RUN apt-get update && \
    apt-get install -y --no-install-recommends docker.io docker-compose-plugin curl && \
    rm -rf /var/lib/apt/lists/*

# Copy requirements and install
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Create directories that are written to at runtime
RUN mkdir -p results logs

# Expose the deployer API/dashboard port (default 80 - containers can bind
# to privileged ports without extra capabilities, unlike bare-metal processes)
EXPOSE 80

HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
    CMD curl -f http://localhost:${DEPLOYER_PORT:-80}/health || exit 1

# Run as a module - this is required because deployer/app.py uses
# package-relative imports internally (`from deployer.config import Config`),
# which only work when Python treats `deployer` as a package (python -m deployer),
# not when the file is executed directly (python deployer/app.py).
CMD ["python3", "-m", "deployer"]
