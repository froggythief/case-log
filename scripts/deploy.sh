#!/bin/sh
set -eu

root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)

if [ ! -d "$root/python_modules/fastapi" ]; then
  held=$(mktemp)
  mv "$root/requirements.txt" "$held"
  status=0
  (cd "$root" && pywrangler sync) || status=$?
  mv "$held" "$root/requirements.txt"
  if [ "$status" -ne 0 ]; then
    exit "$status"
  fi
fi

stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cp "$root/wrangler.toml" "$root/worker.py" "$stage/"
cp -a "$root/app" "$root/python_modules" "$stage/"
find "$stage" -name '__pycache__' -type d -prune -exec rm -rf {} +
find "$stage" -name '*.pyc' -delete

if [ -z "${CLOUDFLARE_API_TOKEN:-}" ] && [ -f "$HOME/.config/cloudflare/config/default.json" ]; then
  CLOUDFLARE_API_TOKEN=$(python3 -c 'import json, os; print(json.load(open(os.path.join(os.environ["HOME"], ".config/cloudflare/config/default.json")))["oauth_token"], end="")')
  export CLOUDFLARE_API_TOKEN
fi

cd "$stage"
exec npx --prefix "$root" wrangler deploy "$@"
