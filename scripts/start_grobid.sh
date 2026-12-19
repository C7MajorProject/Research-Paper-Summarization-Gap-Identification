#!/usr/bin/env bash
# Start the local GROBID service (M2-022). Requires Docker.
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose -f docker/docker-compose.grobid.yml up -d
echo "Waiting for GROBID at http://localhost:8070/api/isalive ..."
for i in $(seq 1 60); do
  if curl -fsS http://localhost:8070/api/isalive >/dev/null 2>&1; then
    echo "GROBID is alive."
    exit 0
  fi
  sleep 5
done
echo "GROBID did not become alive within 300 s" >&2
exit 1
