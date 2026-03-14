#!/usr/bin/env bash
set -euo pipefail

echo "ActuaryOS Local Setup"
echo "====================="

# Check prerequisites
command -v docker >/dev/null 2>&1 || { echo "Docker is required but not installed."; exit 1; }
command -v pnpm >/dev/null 2>&1 || { echo "pnpm is required but not installed."; exit 1; }

# Start services
echo "Starting PostgreSQL and Redis..."
docker-compose up -d

# Wait for PostgreSQL
echo "Waiting for PostgreSQL..."
until docker exec actuaryos-postgres pg_isready -U actuaryos > /dev/null 2>&1; do
  sleep 1
done
echo "PostgreSQL is ready."

# Copy env if not exists
if [ ! -f .env ]; then
  echo "Creating .env from .env.example..."
  cp .env.example .env
fi

# Install dependencies
echo "Installing dependencies..."
pnpm install

# Generate Prisma client
echo "Generating Prisma client..."
pnpm db:generate

# Run migrations
echo "Running migrations..."
pnpm db:migrate

# Seed database
echo "Seeding database..."
pnpm db:seed

echo ""
echo "Setup complete!"
echo "Run 'pnpm --filter api dev' to start the API server."
