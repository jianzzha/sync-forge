#!/usr/bin/env bash
set -euo pipefail

git config --global user.name "sync-forge"
git config --global user.email "sync-forge@noreply.example.com"

exec python -m sync_forge
