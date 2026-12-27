#!/usr/bin/env bash
# Wait until 9router answers inside its container. Usage: wait-ready.sh <container> <port> [seconds]
set -euo pipefail

name=$1 port=$2 limit=${3:-120}
end=$((SECONDS + limit))
while ((SECONDS < end)); do
  if podman exec "${name}" curl -fsS --max-time 5 -o /dev/null "http://127.0.0.1:${port}/api/health" 2>/dev/null; then
    exit 0
  fi
  sleep 1
done
echo "9router did not answer on port ${port} within ${limit} s" >&2
exit 1
