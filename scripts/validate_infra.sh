# Batch 12 — Terraform validation helper
#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_DIR="$ROOT_DIR/infra/environments/dev"

if ! command -v terraform >/dev/null 2>&1; then
  echo "terraform is not installed; perform static review only" >&2
  exit 2
fi

terraform -chdir="$ENV_DIR" fmt -check -recursive
terraform -chdir="$ENV_DIR" init -backend=false
terraform -chdir="$ENV_DIR" validate
