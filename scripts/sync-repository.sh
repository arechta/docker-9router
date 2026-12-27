#!/usr/bin/env bash
# Fetch decolua/9router into build/repository and apply the local patches.
# Usage: bash scripts/sync-repository.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO_DIR="${ROOT}/build/repository"
PATCH_DIR="${ROOT}/patches"

UPSTREAM_URL="${NINEROUTER_UPSTREAM_REPO:-https://github.com/decolua/9router.git}"
# Pinned release. To move to another one, change BOTH values (or set both variables).
UPSTREAM_REF="${NINEROUTER_UPSTREAM_REF:-v0.6.5}"
UPSTREAM_SHA_EXPECTED="${NINEROUTER_UPSTREAM_SHA:-e6214d74f5830fb8f2301cdf449d471031f0e154}"

echo "==> 9router upstream: ${UPSTREAM_URL} @ ${UPSTREAM_REF}"
# The service user owns build/repository but not build/, so the folder itself is never replaced.
mkdir -p "${REPO_DIR}"
[[ -d "${REPO_DIR}/.git" ]] || git -C "${REPO_DIR}" init -q
git -C "${REPO_DIR}" fetch --depth 1 "${UPSTREAM_URL}" "${UPSTREAM_REF}"

sha="$(git -C "${REPO_DIR}" rev-parse 'FETCH_HEAD^{commit}')"
if [[ "${sha}" != "${UPSTREAM_SHA_EXPECTED}" ]]; then
  echo "ERROR: ${UPSTREAM_REF} is ${sha}, expected ${UPSTREAM_SHA_EXPECTED}" >&2
  exit 1
fi
git -C "${REPO_DIR}" reset -q --hard
git -C "${REPO_DIR}" checkout -q --detach "${sha}"
git -C "${REPO_DIR}" clean -qffdx
echo "==> Baseline: ${sha}"

shopt -s nullglob
patches=("${PATCH_DIR}"/*.patch)
for patch in "${patches[@]}"; do
  echo "==> Applying $(basename "${patch}")"
  git -C "${REPO_DIR}" apply "${patch}"
done
echo "OK: ${REPO_DIR} = ${sha} + ${#patches[@]} patch(es)"
