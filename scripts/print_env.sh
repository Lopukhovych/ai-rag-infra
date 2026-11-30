#!/usr/bin/env bash
# Print every /ai-rag/* SSM parameter as .env lines (AI_RAG_<PATH>=value).
# Usage: scripts/print_env.sh > .env.shared
set -euo pipefail
aws ssm get-parameters-by-path --path /ai-rag --recursive \
  --query 'Parameters[].[Name,Value]' --output text |
  while IFS=$'\t' read -r name value; do
    key=$(echo "${name#/}" | tr '[:lower:]/-' '[:upper:]__')
    printf '%s=%s\n' "$key" "$value"
  done | sort
