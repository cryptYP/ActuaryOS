# Docker & Container Orchestration

You are an expert in Docker, Docker Compose, and containerized deployment workflows. Apply these niche patterns for production-grade container setups.

## Dockerfile Best Practices

### Multi-Stage Builds (Always Use These)
```dockerfile
# === Build Stage ===
FROM rust:1.75-slim AS builder
WORKDIR /app
# Cache dependencies first (niche trick: copy only manifests first)
COPY Cargo.toml Cargo.lock ./
RUN mkdir src && echo "fn main() {}" > src/main.rs
RUN cargo build --release  # Caches dependencies
# Now copy real source and rebuild (only app code recompiles)
COPY src/ src/
RUN touch src/main.rs && cargo build --release

# === Runtime Stage ===
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y ca-certificates && rm -rf /var/lib/apt/lists/*
COPY --from=builder /app/target/release/myapp /usr/local/bin/
# Non-root user (ALWAYS do this)
RUN useradd -r -s /bin/false appuser
USER appuser
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s CMD curl -f http://localhost:8080/health || exit 1
CMD ["myapp"]
```

### Node.js Multi-Stage
```dockerfile
FROM node:20-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --only=production

FROM node:20-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM node:20-alpine
WORKDIR /app
RUN addgroup -g 1001 -S nodejs && adduser -S nextjs -u 1001
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
COPY --from=builder /app/public ./public
USER nextjs
EXPOSE 3000
ENV NODE_ENV=production
CMD ["node", "server.js"]
```

### Python (uv-based, fastest)
```dockerfile
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY . .

FROM python:3.12-slim
WORKDIR /app
COPY --from=builder /app /app
ENV PATH="/app/.venv/bin:$PATH"
RUN useradd -r appuser && chown -R appuser /app
USER appuser
CMD ["python", "-m", "myapp"]
```

## Docker Compose Patterns

### Full Development Stack
```yaml
version: "3.9"
services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
      target: builder  # Use build stage for dev (has dev dependencies)
    volumes:
      - .:/app
      - /app/node_modules  # Anonymous volume prevents overwrite
    ports:
      - "3000:3000"
    environment:
      - DATABASE_URL=postgresql://postgres:postgres@db:5432/myapp
      - REDIS_URL=redis://redis:6379
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_started
    develop:  # Docker Compose Watch (hot reload)
      watch:
        - action: sync
          path: ./src
          target: /app/src
        - action: rebuild
          path: ./package.json

  db:
    image: postgres:16-alpine
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./init.sql:/docker-entrypoint-initdb.d/init.sql  # Auto-run on first start
    environment:
      POSTGRES_DB: myapp
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: postgres
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      timeout: 5s
      retries: 5

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data

  # Blockchain-specific: Local Ethereum node
  hardhat:
    image: node:20-alpine
    working_dir: /app
    volumes:
      - ./contracts:/app
    command: npx hardhat node
    ports:
      - "8545:8545"

volumes:
  postgres_data:
  redis_data:
```

### Production Docker Compose
```yaml
version: "3.9"
services:
  app:
    image: ${REGISTRY}/myapp:${TAG:-latest}
    deploy:
      replicas: 3
      resources:
        limits:
          cpus: "1.0"
          memory: 512M
        reservations:
          cpus: "0.25"
          memory: 128M
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"
```

## Niche Docker Patterns

### Layer Caching Optimization
```dockerfile
# Order from least-changing to most-changing:
# 1. System deps (rarely change)
# 2. Language runtime deps (change occasionally)
# 3. App dependencies (change sometimes)
# 4. App source code (changes frequently)
```

### BuildKit Secrets (Never bake secrets into images)
```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=npm_token \
    NPM_TOKEN=$(cat /run/secrets/npm_token) npm ci
```
```bash
docker build --secret id=npm_token,src=.npmrc .
```

### .dockerignore (ALWAYS create this)
```
node_modules
.git
.env*
target/
*.log
.next
dist
__pycache__
.pytest_cache
```

### Container Debugging
```bash
# Exec into running container
docker exec -it <container> /bin/sh

# View logs with timestamps
docker logs -f --since 5m <container>

# Inspect container filesystem without running
docker create --name temp <image> && docker cp temp:/app/config.json . && docker rm temp

# Check image layers and sizes
docker history --no-trunc <image>

# Dive tool for analyzing image layers
dive <image>
```

### Docker Networking
```yaml
# Custom networks for service isolation
networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true  # No external access — DB only reachable from app
```

### Volume Patterns
```yaml
# Named volumes for persistence
volumes:
  db_data:
    driver: local

# Bind mounts for development
volumes:
  - ./src:/app/src:cached  # 'cached' for Mac performance

# tmpfs for sensitive data (never written to disk)
tmpfs:
  - /tmp
  - /run/secrets
```

## Docker Security Checklist

- [ ] Always use specific image tags, never `latest` in production
- [ ] Run as non-root user (`USER 1001`)
- [ ] Use `--no-install-recommends` with apt-get
- [ ] Scan images: `docker scout cves <image>` or `trivy image <image>`
- [ ] Set `read_only: true` on containers where possible
- [ ] Drop capabilities: `cap_drop: [ALL]`, add back only what's needed
- [ ] Use `no-new-privileges: true` security option
- [ ] Never store secrets in ENV — use Docker secrets or mount files
- [ ] Set memory limits to prevent OOM killing other containers
- [ ] Use `.dockerignore` to prevent leaking source/secrets into image
