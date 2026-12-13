#!/usr/bin/env bash
set -euo pipefail
source "${ENV_FILE:-$HOME/techintel-secrets/coolify.env}"
: "${COOLIFY_TOKEN:?}" "${COOLIFY_APP_UUID:?}"
COOLIFY_URL="${COOLIFY_URL:-http://127.0.0.1:8000}"
state_file="$HOME/.local/state/techintel-autodeploy.sha"
sha=$(git ls-remote https://github.com/XuanVietK67/Technology_Inteligence_Platform.git refs/heads/main | awk '{print $1}')
[[ -n "$sha" ]] || exit 1
previous_sha=""
[[ ! -f "$state_file" ]] || previous_sha=$(cat "$state_file")
if [[ "$sha" != "$previous_sha" ]]; then
  mkdir -p "$(dirname "$state_file")"
  curl -fsS -X POST -H "Authorization: Bearer $COOLIFY_TOKEN" "$COOLIFY_URL/api/v1/deploy?uuid=$COOLIFY_APP_UUID"
  printf '%s\n' "$sha" > "$state_file"
fi
