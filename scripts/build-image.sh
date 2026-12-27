#!/usr/bin/env bash
# Build the image as the service user. The tag is new every time: an image that was tested is never overwritten.
#   sudo -u deploy-arechta env XDG_RUNTIME_DIR=/run/user/960 systemd-run --user --pipe --wait --collect \
#     -p MemoryMax=5G -p MemorySwapMax=0 bash /opt/deploy/arechta.dev/container/9router/scripts/build-image.sh 0.6.5-r2
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE="localhost/9router:${1:?usage: build-image.sh <new tag, e.g. 0.6.5-r2>}"

if podman image exists "${IMAGE}"; then
  echo "ERROR: ${IMAGE} exists already, choose a new tag" >&2
  exit 1
fi
[[ -f "${ROOT}/build/repository/package.json" ]] || {
  echo "ERROR: run scripts/sync-repository.sh first" >&2
  exit 1
}

# The mapping keeps the service user's own uid out of the build containers, as in the running unit.
podman build --pull=missing --tag "${IMAGE}" \
  --userns-uid-map=0:1:65536 --userns-gid-map=0:1:65536 \
  --memory=4g --cpu-quota=400000 \
  --dns-option=timeout:10 --dns-option=attempts:5 \
  --file "${ROOT}/build/Containerfile" "${ROOT}/build"

podman image inspect --format 'OK: {{.Id}} {{.Size}} bytes' "${IMAGE}"
