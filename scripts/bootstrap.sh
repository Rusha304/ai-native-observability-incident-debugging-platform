#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

echo "==> Creating virtual environment..."
python3 -m venv .venv

echo "==> Installing dependencies..."
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -e ".[dev]"

if [ ! -f .env ]; then
  cp .env.example .env
  echo "==> Created .env from .env.example"
fi

echo ""
echo "Setup complete! Next steps:"
echo "  source .venv/bin/activate"
echo "  make infra-up-lite    # or: make infra-up"
echo "  make load-runbooks"
echo "  make dev"
