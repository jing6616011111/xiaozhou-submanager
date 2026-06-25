#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="${VERSION:-$(date +%Y%m%d%H%M%S)}"
PACKAGE_NAME="xiaozhou-submanager-${VERSION}"
DIST_DIR="$ROOT_DIR/dist"
STAGE_DIR="$DIST_DIR/$PACKAGE_NAME"

rm -rf "$STAGE_DIR"
mkdir -p "$STAGE_DIR" "$DIST_DIR"

copy_path() {
  local path="$1"
  mkdir -p "$STAGE_DIR/$(dirname "$path")"
  cp -a "$ROOT_DIR/$path" "$STAGE_DIR/$path"
}

copy_path submanager
copy_path deploy
copy_path docs
copy_path scripts
copy_path tests
copy_path Dockerfile
copy_path docker-compose.yml
copy_path install.sh
copy_path README.md
copy_path LICENSE
copy_path .env.example
copy_path .gitignore
copy_path .dockerignore

find "$STAGE_DIR" -type d -name '__pycache__' -prune -exec rm -rf {} +
find "$STAGE_DIR" -type f -name '*.pyc' -delete
rm -rf "$STAGE_DIR/docs/superpowers"

tar -czf "$DIST_DIR/${PACKAGE_NAME}.tar.gz" -C "$DIST_DIR" "$PACKAGE_NAME"
rm -rf "$STAGE_DIR"

printf '%s\n' "$DIST_DIR/${PACKAGE_NAME}.tar.gz"
