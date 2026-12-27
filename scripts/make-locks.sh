#!/usr/bin/env bash
# Renew build/locks for a new upstream version, with a waiting time for new packages (default 14 days).
# Run it as a normal user in a clone of this repository, with the npm of the image (npm 10), then read the diff:
#   bash scripts/sync-repository.sh && bash scripts/make-locks.sh [YYYY-MM-DDTHH:MM:SSZ]
# "No matching version" means upstream asks for a package that is younger: wait, or pass a later time on purpose.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOCKS="${ROOT}/build/locks"
before="${1:-$(date -u -d '14 days ago' '+%Y-%m-%dT%H:%M:%SZ')}"
work="$(mktemp -d)"
trap 'rm -rf "${work}"' EXIT

lock() { (cd "$1" && npm install --package-lock-only --ignore-scripts --no-audit --no-fund --before="${before}"); }

mkdir "${work}/app" "${work}/lazy"
cp "${ROOT}/build/repository/package.json" "${LOCKS}/app/package-lock.json" "${work}/app/"
lock "${work}/app"

# playwright-core and wreq-js: the same versions as in the main lockfile
node - "${work}/app/package-lock.json" "${work}/lazy/package.json" <<'JS'
const fs = require("node:fs");
const [, , lock, to] = process.argv;
const packages = JSON.parse(fs.readFileSync(lock)).packages;
const dependencies = {};
for (const n of ["playwright-core", "wreq-js"]) dependencies[n] = packages[`node_modules/${n}`].version;
fs.writeFileSync(to, JSON.stringify({ name: "9router-lazy-runtime", private: true, dependencies }, null, 2) + "\n");
JS
lock "${work}/lazy"

node "${ROOT}/scripts/check-locks.mjs" "${before}" "${work}/app/package-lock.json" "${work}/lazy/package-lock.json"
cp "${work}/app/package-lock.json" "${LOCKS}/app/"
cp "${work}/lazy/package.json" "${work}/lazy/package-lock.json" "${LOCKS}/lazy-runtime/"
echo "OK: build/locks renewed, packages up to ${before}"
