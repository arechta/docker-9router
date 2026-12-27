#!/bin/sh
set -eu

# Podman sets HOSTNAME to the container name, and Next.js would listen on that address only.
export HOSTNAME=0.0.0.0

exec "$@"
